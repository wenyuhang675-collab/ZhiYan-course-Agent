"""学习笔记接口。

多用户隔离：所有读写都必须带 user_id。
  - Spring Boot 侧从 JWT 提取 userId，通过请求体/查询参数透传
  - 未传时回退到 DEFAULT_USER（兼容旧数据与未登录调试）
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from ..notes import store as notes
from ..notes.store import DEFAULT_USER
from ..video import store as nodes

router = APIRouter(prefix="/api/notes", tags=["notes"])


class CreateNoteRequest(BaseModel):
    course_id: str
    content: str
    title: str = ""
    node_index: int | None = None
    anchor_seconds: float | None = None
    source: str = "MANUAL"
    tags: list[str] = []
    user_id: str | None = None


class UpdateNoteRequest(BaseModel):
    content: str | None = None
    title: str | None = None


def _uid(user_id: str | None) -> str:
    return (user_id or "").strip() or DEFAULT_USER


@router.post("")
async def create(body: CreateNoteRequest) -> dict:
    content = (body.content or "").strip()
    if not content:
        raise HTTPException(400, "笔记内容不能为空")
    if nodes.get_course(body.course_id) is None:
        raise HTTPException(404, f"课程不存在: {body.course_id}")

    title = body.title.strip()
    if not title and body.node_index is not None:
        node = nodes.get_node(body.course_id, body.node_index)
        if node:
            title = node["title"]

    note = notes.create_note(
        course_id=body.course_id,
        content=content,
        title=title,
        node_index=body.node_index,
        anchor_seconds=body.anchor_seconds,
        source=body.source,
        tags=body.tags,
        user_id=_uid(body.user_id),
    )
    indexed = notes.index_note(note)
    return {**note, "indexed": indexed}


@router.get("")
async def list_notes(
    course_id: str | None = Query(None),
    keyword: str = Query(""),
    limit: int = Query(100, ge=1, le=1000),
    user_id: str | None = Query(None),
) -> dict:
    items = notes.list_notes(
        course_id=course_id, limit=limit, keyword=keyword, user_id=_uid(user_id)
    )
    return {"total": len(items), "notes": items, "user_id": _uid(user_id)}


@router.get("/stats")
async def stats(user_id: str | None = Query(None)) -> dict:
    return {**notes.stats(user_id=_uid(user_id)), "user_id": _uid(user_id)}


@router.get("/search")
async def search(
    q: str = Query(..., description="检索词"),
    course_id: str | None = Query(None),
    top_k: int = Query(5, ge=1, le=20),
    user_id: str | None = Query(None),
) -> dict:
    """语义检索笔记。只搜当前用户自己的笔记。"""
    return {
        "query": q,
        "results": notes.search_notes(
            q, course_id=course_id, top_k=top_k, user_id=_uid(user_id)
        ),
        "user_id": _uid(user_id),
    }


@router.post("/reindex")
async def reindex(user_id: str | None = Query(None)) -> dict:
    """重建笔记向量索引（全量，含所有用户；元数据里带 user_id 供过滤）。"""
    return {"indexed": notes.index_all()}


@router.get("/{note_id}")
async def get_note(note_id: str, user_id: str | None = Query(None)) -> dict:
    note = notes.get_note(note_id, user_id=_uid(user_id))
    if note is None:
        raise HTTPException(404, f"笔记不存在或无权限: {note_id}")
    return note


@router.patch("/{note_id}")
async def update_note(
    note_id: str, body: UpdateNoteRequest, user_id: str | None = Query(None)
) -> dict:
    current = notes.get_note(note_id, user_id=_uid(user_id))
    if current is None:
        raise HTTPException(404, f"笔记不存在或无权限: {note_id}")
    note = notes.update_note(note_id, content=body.content, title=body.title)
    if note is None:
        raise HTTPException(404, f"笔记不存在: {note_id}")
    notes.index_note(note)
    return note


@router.delete("/{note_id}")
async def delete_note(note_id: str, user_id: str | None = Query(None)) -> dict:
    if not notes.delete_note(note_id, user_id=_uid(user_id)):
        raise HTTPException(404, f"笔记不存在或无权限: {note_id}")
    notes.remove_from_index(note_id)
    return {"deleted": note_id}
