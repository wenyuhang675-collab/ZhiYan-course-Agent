"""会话接口。

多用户隔离：通过 X-User-Id 请求头识别用户，缺省回退 'local'。
Spring Boot 侧会从 JWT 提取 userId 并注入该头。
"""
from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from ..config import COURSE_ID
from ..memory import store as db

router = APIRouter(prefix="/api/sessions", tags=["sessions"])

DEFAULT_USER = "local"


class CreateSessionRequest(BaseModel):
    title: str | None = None
    course_id: str | None = None


def _uid(x_user_id: str | None) -> str:
    return (x_user_id or "").strip() or DEFAULT_USER


@router.get("")
async def list_sessions(x_user_id: str | None = Header(None)) -> dict:
    return {"sessions": db.list_sessions(user_id=_uid(x_user_id)), "user_id": _uid(x_user_id)}


@router.post("")
async def create_session(
    body: CreateSessionRequest | None = None,
    x_user_id: str | None = Header(None),
) -> dict:
    body = body or CreateSessionRequest()
    session = db.create_session(
        course_id=body.course_id or COURSE_ID,
        title=body.title or "新对话",
        user_id=_uid(x_user_id),
    )
    return session


@router.delete("/{session_id}")
async def delete_session(session_id: str, x_user_id: str | None = Header(None)) -> dict:
    if db.get_session(session_id, user_id=_uid(x_user_id)) is None:
        raise HTTPException(status_code=404, detail="会话不存在或无权限")
    db.delete_session(session_id)
    return {"deleted": session_id}


@router.get("/{session_id}/messages")
async def get_messages(session_id: str, x_user_id: str | None = Header(None)) -> dict:
    if db.get_session(session_id, user_id=_uid(x_user_id)) is None:
        raise HTTPException(status_code=404, detail="会话不存在或无权限")
    messages = db.list_messages(session_id)
    return {
        "messages": [
            {
                "id": m["id"],
                "role": m["role"],
                "content": m["content"],
                "citations": m["citations"],
                "tool_calls": m["tool_calls"],
                "created_at": m["created_at"],
            }
            for m in messages
        ]
    }
