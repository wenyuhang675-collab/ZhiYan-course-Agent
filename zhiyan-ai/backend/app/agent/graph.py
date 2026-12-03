"""LangGraph 智能体：agent ↔ tools 循环。"""
from __future__ import annotations

from typing import Annotated, Any, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.config import get_config
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from ..config import COURSE_ID, MAX_HISTORY_MESSAGES, MAX_TOOL_ROUNDS, SUMMARY_TRIGGER
from ..memory import store as db
from .llm import get_chat_model
from .prompts import SUMMARY_PROMPT, build_system_prompt
from .tools import TOOL_REGISTRY, TOOLS, split_citations


class AgentState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    citations: list[dict]
    summary: str


def _merge_citations(existing: list[dict], new: list[dict]) -> list[dict]:
    seen = {c.get("chunk_id") for c in existing}
    merged = list(existing)
    for c in new:
        if c.get("chunk_id") in seen:
            continue
        seen.add(c.get("chunk_id"))
        item = dict(c)
        item["idx"] = len(merged) + 1
        merged.append(item)
    return merged


def _current_user() -> str:
    """从 LangGraph config 取当前用户 id（画像按用户隔离）。"""
    try:
        cfg = get_config() or {}
        return (cfg.get("configurable") or {}).get("user_id") or "local"
    except Exception:  # noqa: BLE001
        return "local"


def _text_of(message: AnyMessage) -> str:
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)
    return str(content)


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
    except Exception:  # noqa: BLE001 - 摘要失败不影响主流程
        return ""


async def agent_node(state: AgentState) -> dict:
    # LangGraph 1.x 通过 get_config() 读取运行配置，不再作为节点入参注入。
    config = get_config() or {}
    thread_id = (config.get("configurable") or {}).get("thread_id", "")
    messages = state.get("messages") or []
    history = messages[-MAX_HISTORY_MESSAGES:]

    profile = db.get_profile(user_id=_current_user())
    summary = state.get("summary") or (db.latest_summary(thread_id) if thread_id else "")
    system_prompt = build_system_prompt(summary, profile, COURSE_ID)

    llm = get_chat_model().bind_tools(TOOLS)
    response = await llm.ainvoke([SystemMessage(content=system_prompt), *history])

    update: dict = {"messages": [response]}
    if thread_id and len(messages) > SUMMARY_TRIGGER and not state.get("summary"):
        new_summary = await _summarize(messages)
        if new_summary:
            update["summary"] = new_summary
            db.save_summary(thread_id, new_summary)
    return update


async def tools_node(state: AgentState) -> dict:
    last = state["messages"][-1]
    calls = getattr(last, "tool_calls", None) or []
    citations = list(state.get("citations") or [])
    outputs: list[ToolMessage] = []

    for call in calls:
        name = call.get("name", "")
        args = call.get("args") or {}
        tool_call_id = call.get("id", "")
        tool = TOOL_REGISTRY.get(name)
        if tool is None:
            outputs.append(
                ToolMessage(content=f"未知工具：{name}", tool_call_id=tool_call_id, name=name)
            )
            continue
        try:
            raw = await tool.ainvoke(args)
            body, found = split_citations(str(raw))
            if found:
                citations = _merge_citations(citations, found)
        except Exception as exc:  # noqa: BLE001 - 工具失败要回传给模型自愈
            body = f"工具执行失败：{type(exc).__name__}: {exc}"
        outputs.append(ToolMessage(content=body, tool_call_id=tool_call_id, name=name))

    return {"messages": outputs, "citations": citations}


def should_continue(state: AgentState) -> str:
    messages = state.get("messages") or []
    last = messages[-1] if messages else None
    if not isinstance(last, AIMessage) or not getattr(last, "tool_calls", None):
        return END
    rounds = sum(1 for m in messages if isinstance(m, AIMessage) and getattr(m, "tool_calls", None))
    if rounds >= MAX_TOOL_ROUNDS:
        return END
    return "tools"


def build_graph(checkpointer: Any = None):
    builder = StateGraph(AgentState)
    builder.add_node("agent", agent_node)
    builder.add_node("tools", tools_node)
    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
    builder.add_edge("tools", "agent")
    return builder.compile(checkpointer=checkpointer)
