"""课程旁听智能体：带着「学生当前看到哪」的上下文回答问题。

与总智能体的区别：
  - 知识范围限定在本课程的知识点
  - 系统提示词里注入「当前节点」的 PPT 原文与老师讲解
  - 引用时标明时间段，学生可据此跳回视频

这就是架构文档里说的「旁听」：它知道你现在站在视频的哪一分钟。
"""
from __future__ import annotations

from typing import Annotated, Any, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.config import get_config
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from ..config import MAX_TOOL_ROUNDS
from ..memory import store as db
from ..video import index as node_index
from ..video import store as nodes
from .llm import get_chat_model
from .tools import CITATION_MARKER, normalize_tool_name, split_citations

SYSTEM_PROMPT = """你是「知言」，正在陪学生观看课程《{course_title}》的视频。

## 学生当前所在的位置
这是最重要的上下文——学生说「这里」「刚才」「这一段」都指当前知识点。

- 知识点 #{index}：{title}
- 时间段：{start_str} – {end_str}
- PPT 原文（考点，最权威）：
{slide_text}
- 老师在该节点的讲解（语音转写）：
{narration}
- 该节点总结：{summary}
- 关键点：
{key_points}

## 回答规则
1. **优先基于上面「当前节点」的内容回答**，不要凭空发挥。
2. 当前节点内容不足以回答时，调用 search_nodes 检索本节课的其他知识点。
3. 引用内容时标明时间段，格式如「（{start_str} 附近）」，方便学生跳回去看。
4. 明确区分「PPT 上写的」（考点原文）和「老师额外讲的」（理解性补充）。
5. 面向学生，简体中文，简洁清楚，可以用 Markdown。
6. 本节课没有讲到的内容，明确说「这节课没有讲到」，不要编造。
7. 学生提到学习目标、进度、薄弱点时，**必须调用 save_learning_note 工具写入**，不要只在回复里说「记住了」。

## 学生学习画像
{profile}
"""


class CourseState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    citations: list[dict]
    course_id: str
    seconds: float


def _current_user() -> str:
    """从 LangGraph config 取当前用户 id，实现画像按用户隔离。"""
    try:
        from langgraph.config import get_config

        cfg = get_config() or {}
        return (cfg.get("configurable") or {}).get("user_id") or "local"
    except Exception:  # noqa: BLE001
        return "local"


def _fmt_time(sec: float) -> str:
    sec = int(max(0, sec))
    return f"{sec // 60:02d}:{sec % 60:02d}"


def make_course_tools(course_id: str) -> list:
    """构造绑定到某课程的工具集（工具只在本科目内检索）。"""

    @tool
    def search_nodes(query: str, top_k: int = 5) -> str:
        """检索本节课的知识点。当当前节点内容不足以回答时使用。

        Args:
            query: 检索词，中文，尽量具体。
            top_k: 返回条数，默认 5。
        """
        hits = node_index.search(query, course_id=course_id, top_k=top_k)
        if not hits:
            return "（本节课没有检索到相关内容）"
        blocks = []
        for i, h in enumerate(hits, start=1):
            blocks.append(
                f"[{i}] 知识点 #{h['node_index']}《{h['title']}》"
                f"（{_fmt_time(h['start'])}–{_fmt_time(h['end'])}）\n"
                f"{h.get('summary') or h.get('snippet', '')}"
            )
        payload = [
            {
                "idx": i,
                "node_index": h["node_index"],
                "title": h["title"],
                "start": h["start"],
                "end": h["end"],
                "score": h["score"],
                "chapter": f"知识点 #{h['node_index']}",
                "section": h["title"],
                "snippet": (h.get("summary") or h.get("snippet", ""))[:160],
                "content": h.get("summary") or h.get("snippet", ""),
                "source": course_id,
            }
            for i, h in enumerate(hits, start=1)
        ]
        return "\n\n".join(blocks) + CITATION_MARKER + __import__("json").dumps(
            payload, ensure_ascii=False
        )

    @tool
    def list_outline() -> str:
        """列出本节课的全部知识点及时间段，用于回答「这节课讲了什么」。"""
        items = nodes.list_nodes(course_id)
        if not items:
            return "（本节课没有知识点数据）"
        lines = [f"本节课共 {len(items)} 个知识点："]
        for n in items:
            lines.append(
                f"- #{n['index']} {n['title']}（{_fmt_time(n['start'])}–{_fmt_time(n['end'])}）"
            )
        return "\n".join(lines)

    @tool
    def save_learning_note(topic: str, summary: str) -> str:
        """记录学生的学习目标、进度或薄弱点，写入长期学习画像。

        Args:
            topic: 简短主题，例如「学习目标」「已学章节」「薄弱点」。
            summary: 具体内容，一句话说清。
        """
        db.set_profile(topic.strip(), summary.strip(), user_id=_current_user())
        return f"已记录：{topic} → {summary}"

    @tool
    def get_learning_profile() -> str:
        """读取学生已记录的学习画像。回答「我学到哪了」这类问题前调用。"""
        profile = db.get_profile(user_id=_current_user())
        if not profile:
            return "（学习画像为空）"
        return "学生学习画像：\n" + "\n".join(f"- {k}：{v}" for k, v in profile.items())

    return [search_nodes, list_outline, save_learning_note, get_learning_profile]


def _build_system_prompt(course: dict, node: dict | None, seconds: float, profile: dict) -> str:
    if node:
        kps = node.get("key_points") or []
        ctx = {
            "index": node["index"],
            "title": node["title"],
            "start_str": _fmt_time(node["start"]),
            "end_str": _fmt_time(node["end"]),
            "slide_text": (node.get("slide_text") or "（未识别到文字）")[:1200],
            "narration": (node.get("narration") or "（无语音内容）")[:1500],
            "summary": node.get("summary") or "（暂无总结）",
            "key_points": "\n".join(f"  - {p}" for p in kps) or "  （暂无）",
        }
    else:
        ctx = {
            "index": 0,
            "title": "（尚未定位到具体知识点）",
            "start_str": _fmt_time(seconds),
            "end_str": _fmt_time(seconds),
            "slide_text": "（无）",
            "narration": "（无）",
            "summary": "（无）",
            "key_points": "  （无）",
        }
    profile_text = "；".join(f"{k}：{v}" for k, v in profile.items()) if profile else "（暂无）"
    return SYSTEM_PROMPT.format(
        course_title=course.get("title", ""),
        profile=profile_text,
        **ctx,
    )


def build_course_graph(checkpointer: Any = None, course_id: str = ""):
    """构造课程旁听智能体的图。"""
    tools = make_course_tools(course_id)
    tool_registry = {t.name: t for t in tools}

    async def agent_node(state: CourseState) -> dict:
        config = get_config() or {}
        session_id = (config.get("configurable") or {}).get("thread_id", "")
        messages = state.get("messages") or []

        course = nodes.get_course(course_id) or {"title": course_id}
        seconds = float(state.get("seconds") or 0.0)
        node = nodes.node_at(course_id, seconds)
        # 注意必须带 user_id：不带的话默认读 'local' 的画像，
        # 多用户场景下所有人看到的都是同一个人的学习目标/薄弱点。
        profile = db.get_profile(user_id=_current_user())

        system_prompt = _build_system_prompt(course, node, seconds, profile)
        llm = get_chat_model().bind_tools(tools)
        response = await llm.ainvoke(
            [SystemMessage(content=system_prompt), *messages[-12:]]
        )
        return {"messages": [response]}

    async def tools_node(state: CourseState) -> dict:
        last = state["messages"][-1]
        calls = getattr(last, "tool_calls", None) or []
        citations = list(state.get("citations") or [])
        outputs: list[ToolMessage] = []
        for call in calls:
            name = normalize_tool_name(call.get("name", ""), tool_registry)
            args = call.get("args") or {}
            tool_call_id = call.get("id", "")
            impl = tool_registry.get(name)
            if impl is None:
                outputs.append(
                    ToolMessage(content=f"未知工具：{name}", tool_call_id=tool_call_id, name=name)
                )
                continue
            try:
                raw = await impl.ainvoke(args)
                body, found = split_citations(str(raw))
                if found:
                    seen = {c.get("node_index") for c in citations}
                    for c in found:
                        if c.get("node_index") in seen:
                            continue
                        c = dict(c)
                        c["idx"] = len(citations) + 1
                        citations.append(c)
            except Exception as exc:  # noqa: BLE001
                body = f"工具执行失败：{type(exc).__name__}: {exc}"
            outputs.append(ToolMessage(content=body, tool_call_id=tool_call_id, name=name))
        return {"messages": outputs, "citations": citations}

    async def answer_node(state: CourseState) -> dict:
        """工具轮次耗尽时的强制收尾：不再调工具，直接让模型输出正文。

        为什么需要：should_continue 在 rounds >= MAX_TOOL_ROUNDS 时直接 END，
        而最后一条 AI 消息往往只带 tool_calls、没有正文，结果 SSE 的
        done.content 为空，用户看到一条空白回答。
        """
        config = get_config() or {}
        messages = state.get("messages") or []
        course = nodes.get_course(course_id) or {"title": course_id}
        seconds = float(state.get("seconds") or 0.0)
        node = nodes.node_at(course_id, seconds)
        profile = db.get_profile(user_id=_current_user())
        system_prompt = _build_system_prompt(course, node, seconds, profile)
        # 关键：不 bind_tools，强制模型给结论而不是继续请求工具
        llm = get_chat_model().bind_tools([])
        response = await llm.ainvoke(
            [
                SystemMessage(content=system_prompt),
                *messages[-12:],
                HumanMessage(
                    content="请基于上面已经查到的内容直接回答我的问题，不要再调用工具。"
                ),
            ]
        )
        return {"messages": [response]}

    def should_continue(state: CourseState) -> str:
        messages = state.get("messages") or []
        last = messages[-1] if messages else None
        if not isinstance(last, AIMessage) or not getattr(last, "tool_calls", None):
            return END
        rounds = sum(
            1 for m in messages if isinstance(m, AIMessage) and getattr(m, "tool_calls", None)
        )
        # 工具轮次用尽 → 走收尾节点生成正文，而不是直接 END 留下空回答
        return "answer" if rounds >= MAX_TOOL_ROUNDS else "tools"

    builder = StateGraph(CourseState)
    builder.add_node("agent", agent_node)
    builder.add_node("tools", tools_node)
    builder.add_node("answer", answer_node)
    builder.add_edge(START, "agent")
    builder.add_conditional_edges(
        "agent", should_continue, {"tools": "tools", "answer": "answer", END: END}
    )
    builder.add_edge("tools", "agent")
    builder.add_edge("answer", END)
    return builder.compile(checkpointer=checkpointer)
