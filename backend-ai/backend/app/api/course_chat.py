"""课程旁听对话接口：带「当前播放位置」的 SSE 问答。

POST /api/courses/{course_id}/chat/stream
  body: {session_id?, message, seconds}
  每次请求都会把 seconds 定位到的知识点注入系统提示词。

旁听智能体的图按课程缓存，避免每次请求重建。
"""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from typing import Any, AsyncIterator

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from pydantic import BaseModel

from ..agent.course_agent import _fmt_time, build_course_graph
from ..agent.tools import normalize_tool_name
from ..memory import store as db
from ..video import index as node_index
from ..video import store as nodes

router = APIRouter(prefix="/api/courses", tags=["course-chat"])

# 每个课程一个图（共享 checkpointer 连接）
_graph_cache: dict[str, Any] = {}


class CourseChatRequest(BaseModel):
    session_id: str | None = None
    message: str
    seconds: float = 0.0
    top_k: int = 5


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _chunk_text(chunk: Any) -> str:
    content = getattr(chunk, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            part.get("text", "") if isinstance(part, dict) else str(part) for part in content
        )
    return ""


def _reasoning_text(chunk: Any) -> str:
    kwargs = getattr(chunk, "additional_kwargs", {}) or {}
    value = kwargs.get("reasoning_content") or kwargs.get("reasoning")
    return value if isinstance(value, str) else ""


def _get_graph(app: Any, course_id: str):
    if course_id not in _graph_cache:
        _graph_cache[course_id] = build_course_graph(
            checkpointer=app.state.checkpointer, course_id=course_id
        )
    return _graph_cache[course_id]


@router.post("/{course_id}/chat/stream")
async def course_chat(
    course_id: str,
    body: CourseChatRequest,
    request: Request,
    x_user_id: str | None = Header(None),
):
    app = request.app
    course = nodes.get_course(course_id)
    if course is None:
        raise HTTPException(404, f"课程不存在: {course_id}")

    text = (body.message or "").strip()
    if not text:
        return StreamingResponse(
            iter([_sse("error", {"code": "empty_message", "message": "消息不能为空"})]),
            media_type="text/event-stream",
        )

    user_id = (x_user_id or "").strip() or "local"

    # 会话（复用 sessions 表，title 前缀区分）
    session = db.get_session(body.session_id, user_id=user_id) if body.session_id else None
    if session is None:
        session = db.create_session(
            course_id=f"video:{course_id}",
            title=f"[旁听] {course['title']}",
            user_id=user_id,
        )
    sid = session["id"]
    if db.count_messages(sid) == 0:
        db.auto_title(sid, text)
    db.add_message(sid, "user", text)

    node = nodes.node_at(course_id, body.seconds)
    graph = _get_graph(app, course_id)

    async def event_stream() -> AsyncIterator[str]:
        parts: list[str] = []
        citations: list[dict] = []
        tool_events: list[dict] = []
        tool_start: dict[str, float] = {}
        message_id = ""

        yield _sse(
            "meta",
            {
                "session_id": sid,
                "course_id": course_id,
                "course_title": course["title"],
                "seconds": body.seconds,
                "llm": {"model": app.state.model_name},
                "node": None
                if node is None
                else {
                    "index": node["index"],
                    "title": node["title"],
                    "start": node["start"],
                    "end": node["end"],
                    "range": f"{_fmt_time(node['start'])}–{_fmt_time(node['end'])}",
                },
            },
        )
        if node:
            yield _sse(
                "node_context",
                {
                    "index": node["index"],
                    "title": node["title"],
                    "start": node["start"],
                    "end": node["end"],
                    "summary": node["summary"],
                    "key_points": node["key_points"],
                },
            )

        config = {
            "configurable": {
                "thread_id": f"course:{course_id}:{sid}",
                "user_id": user_id,
            }
        }
        payload = {
            "messages": [HumanMessage(content=text)],
            "citations": [],
            "course_id": course_id,
            "seconds": body.seconds,
        }

        try:
            async for event in graph.astream_events(payload, config=config, version="v2"):
                if await request.is_disconnected():
                    break
                kind = event.get("event")
                graph_node = (event.get("metadata") or {}).get("langgraph_node")
                data = event.get("data") or {}

                if kind == "on_chat_model_stream" and graph_node == "agent":
                    chunk = data.get("chunk")
                    if chunk is None:
                        continue
                    reasoning = _reasoning_text(chunk)
                    if reasoning:
                        yield _sse("thinking", {"text": reasoning})
                    delta = _chunk_text(chunk)
                    if delta:
                        parts.append(delta)
                        yield _sse("token", {"text": delta})

                elif kind == "on_tool_start" and graph_node != "answer":
                    # 不按 graph_node == "tools" 判断：LangGraph 的 on_tool_start
                    # 元数据里 langgraph_node 指向发起调用的节点（agent），
                    # 用 tools 匹配会永远不成立，工具卡片就永远不显示。
                    name = normalize_tool_name(event.get("name", ""), ("search_nodes", "list_outline", "save_learning_note", "get_learning_profile"))
                    tool_id = event.get("run_id", name)
                    tool_start[tool_id] = time.perf_counter()
                    yield _sse(
                        "tool_call", {"id": tool_id, "name": name, "args": data.get("input") or {}}
                    )

                elif kind == "on_tool_end" and graph_node != "answer":
                    name = normalize_tool_name(event.get("name", ""), ("search_nodes", "list_outline", "save_learning_note", "get_learning_profile"))
                    elapsed = int(
                        (time.perf_counter() - tool_start.get(tool_id, time.perf_counter())) * 1000
                    )
                    preview = str(getattr(data.get("output"), "content", data.get("output")))
                    if "<<CIT>>" in preview:
                        body_text, _, payload_json = preview.partition("<<CIT>>")
                        preview = body_text
                        try:
                            found = json.loads(payload_json)
                        except json.JSONDecodeError:
                            found = []
                        if found:
                            citations = _merge(citations, found)
                            yield _sse("citations", citations)
                    tool_events.append({"id": tool_id, "name": name, "latency_ms": elapsed})
                    yield _sse(
                        "tool_result",
                        {
                            "id": tool_id,
                            "name": name,
                            "ok": True,
                            "preview": preview[:300],
                            "latency_ms": elapsed,
                        },
                    )

            state = await graph.aget_state(config)
            state_cites = (state.values or {}).get("citations") or []
            if state_cites and len(state_cites) > len(citations):
                citations = state_cites
                yield _sse("citations", citations)

            answer = "".join(parts).strip()
            # 兜底：部分网关/模型在该请求下不逐 token 流式返回（on_chat_model_stream 无事件），
            # 此时 parts 为空但图状态里已有最终回复。不回填就会「done 的 content 为空」，
            # 前端看到一条空白回答。与 chat.py 的降级兜底是同一类问题。
            if not answer:
                final_msgs = (state.values or {}).get("messages") or []
                for m in reversed(final_msgs):
                    raw_content = getattr(m, "content", "")
                    if isinstance(raw_content, list):
                        raw_content = "".join(
                            p.get("text", "") if isinstance(p, dict) else str(p)
                            for p in raw_content
                        )
                    fallback_text = str(raw_content or "").strip()
                    if fallback_text and getattr(m, "type", "") == "ai":
                        answer = fallback_text
                        break
            if answer:
                message_id = db.add_message(sid, "assistant", answer, citations, tool_events)
            db.touch_session(sid)
            yield _sse("done", {"message_id": message_id, "content": answer})

        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            yield _sse("error", {"code": "agent_error", "message": f"{type(exc).__name__}: {exc}"})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _merge(existing: list[dict], new: list[dict]) -> list[dict]:
    seen = {c.get("node_index") for c in existing}
    merged = list(existing)
    for c in new:
        if c.get("node_index") in seen:
            continue
        seen.add(c.get("node_index"))
        item = dict(c)
        item["idx"] = len(merged) + 1
        merged.append(item)
    return merged
