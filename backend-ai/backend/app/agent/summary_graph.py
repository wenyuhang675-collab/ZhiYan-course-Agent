"""总智能体：跨课程学习助手（LangGraph agent ↔ tools 循环）。

与课程旁听智能体的区别见 summary_agent.py 的说明。
"""
from __future__ import annotations

from typing import Annotated, Any, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.config import get_config
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from ..config import MAX_HISTORY_MESSAGES, MAX_TOOL_ROUNDS, SUMMARY_TRIGGER
from ..memory import store as db
from .llm import get_chat_model
from .prompts import SUMMARY_PROMPT
from .summary_agent import build_summary_prompt
from .summary_tools import SUMMARY_TOOL_REGISTRY, SUMMARY_TOOLS
from .tools import normalize_tool_name, split_citations, split_quiz


class SummaryState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    citations: list[dict]
    summary: str


def _text_of(message: AnyMessage) -> str:
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)
    return str(content)


def _current_user() -> str:
    try:
        cfg = get_config() or {}
        return (cfg.get("configurable") or {}).get("user_id") or "local"
    except Exception:  # noqa: BLE001
        return "local"


async def _summarize(messages: list[AnyMessage]) -> str:
    lines: list[str] = []
    for m in messages:
        if isinstance(m, HumanMessage):
            lines.append(f"学生：{_text_of(m)}")
        elif isinstance(m, AIMessage):
            lines.append(f"助手：{_text_of(m)}")
    transcript = "\n".join(lines)[-3000:]
    if not transcript.strip():
        return ""
    try:
        llm = get_chat_model(temperature=0.2, streaming=False)
        resp = await llm.ainvoke(SUMMARY_PROMPT.format(transcript=transcript))
        return _text_of(resp).strip()
    except Exception:  # noqa: BLE001
        return ""


async def summary_agent_node(state: SummaryState) -> dict:
    config = get_config() or {}
    thread_id = (config.get("configurable") or {}).get("thread_id", "")
    messages = state.get("messages") or []
    history = messages[-MAX_HISTORY_MESSAGES:]

    profile = db.get_profile(user_id=_current_user())
    summary = state.get("summary") or (db.latest_summary(thread_id) if thread_id else "")
    system_prompt = build_summary_prompt(profile)
    if summary:
        system_prompt += f"\n\n## 本次会话摘要\n{summary}"

    llm = get_chat_model().bind_tools(SUMMARY_TOOLS)
    response = await llm.ainvoke([SystemMessage(content=system_prompt), *history])

    update: dict = {"messages": [response]}
    if thread_id and len(messages) > SUMMARY_TRIGGER and not state.get("summary"):
        new_summary = await _summarize(messages)
        if new_summary:
            update["summary"] = new_summary
            db.save_summary(thread_id, new_summary)
    return update


async def summary_tools_node(state: SummaryState) -> dict:
    last = state["messages"][-1]
    calls = getattr(last, "tool_calls", None) or []
    citations = list(state.get("citations") or [])
    outputs: list[ToolMessage] = []

    for call in calls:
        name = normalize_tool_name(call.get("name", ""), SUMMARY_TOOL_REGISTRY)
        args = call.get("args") or {}
        tool_call_id = call.get("id", "")
        tool = SUMMARY_TOOL_REGISTRY.get(name)
        if tool is None:
            outputs.append(
                ToolMessage(content=f"未知工具：{name}", tool_call_id=tool_call_id, name=name)
            )
            continue
        try:
            raw = await tool.ainvoke(args)
            body, found = split_citations(str(raw))
            if found:
                seen = {c.get("node_index") for c in citations}
                for c in found:
                    key = (c.get("course_id"), c.get("node_index"))
                    if c.get("node_index") in seen:
                        continue
                    seen.add(c.get("node_index"))
                    c = dict(c)
                    c["idx"] = len(citations) + 1
                    citations.append(c)
            # 出题工具的题目数据走 <<QUIZ>> 标记，必须从给模型的正文里剥掉，
            # 否则整份 JSON 会灌进上下文（既费 token 又干扰模型）。
            if "<<QUIZ>>" in body:
                body, _quiz = split_quiz(body)
        except Exception as exc:  # noqa: BLE001
            body = f"工具执行失败：{type(exc).__name__}: {exc}"
        outputs.append(ToolMessage(content=body, tool_call_id=tool_call_id, name=name))

    return {"messages": outputs, "citations": citations}


def _should_continue(state: SummaryState) -> str:
    messages = state.get("messages") or []
    last = messages[-1] if messages else None
    if not isinstance(last, AIMessage) or not getattr(last, "tool_calls", None):
        return END
    rounds = sum(
        1 for m in messages if isinstance(m, AIMessage) and getattr(m, "tool_calls", None)
    )
    return END if rounds >= MAX_TOOL_ROUNDS else "tools"


def build_summary_graph(checkpointer: Any = None):
    builder = StateGraph(SummaryState)
    builder.add_node("agent", summary_agent_node)
    builder.add_node("tools", summary_tools_node)
    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", _should_continue, {"tools": "tools", END: END})
    builder.add_edge("tools", "agent")
    return builder.compile(checkpointer=checkpointer)
