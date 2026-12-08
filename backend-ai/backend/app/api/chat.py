"""总智能体对话接口（跨课程）。

与课程旁听接口（/api/courses/{id}/chat/stream）的区别：
  - 本接口是**跨课程**的，回答「我学过什么」「哪门课讲过 X」「我记过什么」
  - 旁听接口锁定单个视频，回答「这里讲的什么」
"""
from __future__ import annotations

import asyncio
import json
import time
from typing import Any, AsyncIterator

from fastapi import APIRouter, Header, Request
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from pydantic import BaseModel

from ..agent.summary_graph import SUMMARY_TOOL_REGISTRY
from ..agent.tools import normalize_tool_name, split_quiz
from ..config import COURSE_ID, MAX_HISTORY_MESSAGES
from ..memory import store as db
from ..video import index as node_index

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str
    course_id: str | None = None
    seconds: float | None = None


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


def _merge_citations(existing: list[dict], new: list[dict]) -> list[dict]:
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


@router.post("/stream")
async def chat_stream(
    body: ChatRequest,
    request: Request,
    x_user_id: str | None = Header(None),
) -> StreamingResponse:
    app = request.app
    graph = app.state.summary_graph
    user_id = (x_user_id or "").strip() or "local"

    text = (body.message or "").strip()
    if not text:
        return StreamingResponse(
            iter([_sse("error", {"code": "empty_message", "message": "消息不能为空"})]),
            media_type="text/event-stream",
        )

    course_id = body.course_id or COURSE_ID
    session = db.get_session(body.session_id, user_id=user_id) if body.session_id else None
    if session is None:
        session = db.create_session(course_id=course_id, title="新对话", user_id=user_id)
    sid = session["id"]
    if db.count_messages(sid) == 0:
        db.auto_title(sid, text)
    db.add_message(sid, "user", text)

    history_turns = min(db.count_messages(sid) // 2, MAX_HISTORY_MESSAGES)
    summary = db.latest_summary(sid)
    profile = db.get_profile(user_id=user_id)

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
                "agent": "summary",
                "user_id": user_id,
                "llm": {"model": app.state.model_name},
                "index": {"chunks": app.state.index_chunks},
            },
        )
        yield _sse(
            "memory",
            {
                "user_id": user_id,
                "history_turns": history_turns,
                "has_summary": bool(summary),
                "profile_keys": list(profile.keys()),
            },
        )

        config = {
            "configurable": {
                "thread_id": sid,
                "user_id": user_id,
            }
        }
        payload = {
            "messages": [HumanMessage(content=text)],
            "citations": [],
            "summary": summary,
        }

        try:
            async for event in graph.astream_events(payload, config=config, version="v2"):
                if await request.is_disconnected():
                    break
                kind = event.get("event")
                node = (event.get("metadata") or {}).get("langgraph_node")
                data = event.get("data") or {}

                if kind == "on_chat_model_stream" and node == "agent":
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

                elif kind == "on_tool_start" and node != "answer":
                    # 不按 node == "tools" 判断：on_tool_start 的 langgraph_node
                    # 指向发起调用的节点（agent），用 tools 匹配永不成立。
                    name = normalize_tool_name(event.get("name", ""), SUMMARY_TOOL_REGISTRY)
                    tool_id = event.get("run_id", name)
                    tool_start[tool_id] = time.perf_counter()
                    yield _sse(
                        "tool_call",
                        {"id": tool_id, "name": name, "args": data.get("input") or {}},
                    )

                elif kind == "on_tool_end" and node != "answer":
                    name = normalize_tool_name(event.get("name", ""), SUMMARY_TOOL_REGISTRY)
                    tool_id = event.get("run_id", name)
                    elapsed = int(
                        (time.perf_counter() - tool_start.get(tool_id, time.perf_counter())) * 1000
                    )
                    preview = str(getattr(data.get("output"), "content", data.get("output")))
                    if "<<QUIZ>>" in preview:
                        # 出题：题目数据交给前端渲染卡片，给模型的正文只留引导语
                        body_text, quiz_payload = split_quiz(preview)
                        preview = body_text
                        if quiz_payload:
                            yield _sse("quiz", quiz_payload)
                    elif "<<CIT>>" in preview:
                        body_text, _, payload_json = preview.partition("<<CIT>>")
                        preview = body_text
                        try:
                            found = json.loads(payload_json)
                        except json.JSONDecodeError:
                            found = []
                        if found:
                            citations = _merge_citations(citations, found)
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
            # 检查是否有降级标记（agent_node 写进 messages 的 additional_kwargs）
            final_ai = next(
                (m for m in reversed((state.values or {}).get("messages", []))
                 if hasattr(m, "additional_kwargs")), None
            )
            degraded = False
            if final_ai is not None:
                kw = getattr(final_ai, "additional_kwargs", {}) or {}
                if kw.get("_degraded") or kw.get("_fallback_from"):
                    degraded = True
                    yield _sse("fallback", {
                        "from": kw.get("_fallback_from", "primary"),
                        "to": kw.get("_fallback_to", "备用模型"),
                        "message": "主模型繁忙，已切换到备用模型，回答可能较简略",
                    })
                # 降级回答走的是非流式 ainvoke，不会触发 on_chat_model_stream，
                # 所以 parts 为空——必须在这里显式补上文本，否则用户看不到回答且不会入库。
                if degraded:
                    degraded_text = getattr(final_ai, "content", "") or ""
                    if degraded_text:
                        parts.append(degraded_text)
                        yield _sse("token", {"text": degraded_text})
            state_cites = (state.values or {}).get("citations") or []
            if state_cites and len(state_cites) > len(citations):
                citations = state_cites
                yield _sse("citations", citations)

            answer = "".join(parts).strip()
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


@router.post("/route")
async def route(body: ChatRequest, x_user_id: str | None = Header(None)) -> dict:
    """判断问题该给总智能体还是课程旁听智能体（供前端做入口切换）。"""
    from ..agent.summary_agent import route_question

    target, source = await route_question(body.message or "")
    return {
        "question": body.message,
        "target": target,
        "source": source,  # keyword = 关键词命中（零延迟）；llm = 走了模型判断
        "hint": (
            "这个问题和当前播放位置有关，建议在播放页右侧的课程助手里提问"
            if target == "course"
            else "这个问题由总智能体跨课程回答"
        ),
        "user_id": (x_user_id or "").strip() or "local",
    }


@router.get("/courses")
async def all_courses() -> dict:
    """总智能体视角：平台所有已解析课程 + 统计。"""
    from ..video import store as nodes

    return {
        "courses": nodes.list_courses(),
        "stats": nodes.stats(),
        "vector": node_index.index_stats(),
    }
