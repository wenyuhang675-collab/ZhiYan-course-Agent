"""学习笔记：数据访问 + 向量索引。

一键保存笔记要解决三件事：
  1. **落库**（不能只存在前端 state 里，刷新就没了）
  2. **带时间锚点**（anchor_seconds，点击跳回视频那一刻）
  3. **可被检索**（同步进向量库，这样「我之前记了什么」问得出来）

第 3 条才是笔记的长期价值：不检索的笔记等于存进黑洞。
"""
from __future__ import annotations

import json
import time
import uuid
from typing import Any

from langchain_chroma import Chroma

from ..config import CHROMA_DIR
from ..memory.store import get_conn

COLLECTION = "study_notes"

# 未登录/旧数据的归属者。生产环境应始终传真实 user_id。
DEFAULT_USER = "local"

SOURCE_LABELS = {
    "AUTO_SUMMARY": "节点总结",
    "TEACHER_ADDITION": "老师补充",
    "MANUAL": "手动记录",
    "USER_QUESTION": "问答沉淀",
}

_note_store: Chroma | None = None


# ---------------------------------------------------------------- 存储


def create_note(
    course_id: str,
    content: str,
    title: str = "",
    node_index: int | None = None,
    anchor_seconds: float | None = None,
    source: str = "MANUAL",
    tags: list[str] | None = None,
    user_id: str = "local",
) -> dict[str, Any]:
    note_id = uuid.uuid4().hex[:12]
    now = time.time()
    conn = get_conn()
    conn.execute(
        """
        INSERT INTO study_notes(id, user_id, course_id, node_index, anchor_seconds,
                                title, content, source, tags, created_at, updated_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            note_id,
            user_id,
            course_id,
            node_index,
            anchor_seconds,
            title,
            content,
            source,
            json.dumps(tags or [], ensure_ascii=False),
            now,
            now,
        ),
    )
    conn.commit()
    return get_note(note_id) or {}


def _decode(row: Any) -> dict[str, Any]:
    d = dict(row)
    d["tags"] = json.loads(d.get("tags") or "[]")
    d["source_label"] = SOURCE_LABELS.get(d.get("source") or "", d.get("source") or "")
    return d


def get_note(note_id: str, user_id: str | None = None) -> dict[str, Any] | None:
    """取单条笔记。传 user_id 时校验归属（防止越权读取）。"""
    if user_id is None:
        row = get_conn().execute("SELECT * FROM study_notes WHERE id=?", (note_id,)).fetchone()
    else:
        row = get_conn().execute(
            "SELECT * FROM study_notes WHERE id=? AND user_id=?", (note_id, user_id)
        ).fetchone()
    return _decode(row) if row else None


def list_notes(
    course_id: str | None = None,
    limit: int = 100,
    keyword: str = "",
    user_id: str = DEFAULT_USER,
) -> list[dict[str, Any]]:
    """列出笔记。**必须传 user_id**，只返回该用户的笔记（多用户隔离）。"""
    sql = "SELECT * FROM study_notes WHERE user_id=?"
    params: list[Any] = [user_id]
    if course_id:
        sql += " AND course_id=?"
        params.append(course_id)
    if keyword:
        sql += " AND (content LIKE ? OR title LIKE ?)"
        params.extend([f"%{keyword}%", f"%{keyword}%"])
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    rows = get_conn().execute(sql, params).fetchall()
    return [_decode(r) for r in rows]


def update_note(
    note_id: str, content: str | None = None, title: str | None = None
) -> dict[str, Any] | None:
    note = get_note(note_id)
    if note is None:
        return None
    conn = get_conn()
    conn.execute(
        "UPDATE study_notes SET content=?, title=?, updated_at=? WHERE id=?",
        (
            content if content is not None else note["content"],
            title if title is not None else note["title"],
            time.time(),
            note_id,
        ),
    )
    conn.commit()
    return get_note(note_id)


def delete_note(note_id: str, user_id: str = DEFAULT_USER) -> bool:
    """删除笔记。**只能删自己的**（where 条件带 user_id）。"""
    conn = get_conn()
    cur = conn.execute(
        "DELETE FROM study_notes WHERE id=? AND user_id=?", (note_id, user_id)
    )
    conn.commit()
    return cur.rowcount > 0


def stats(user_id: str = DEFAULT_USER) -> dict[str, Any]:
    conn = get_conn()
    total = conn.execute(
        "SELECT COUNT(*) AS c FROM study_notes WHERE user_id=?", (user_id,)
    ).fetchone()["c"]
    rows = conn.execute(
        "SELECT course_id, COUNT(*) AS c FROM study_notes WHERE user_id=? GROUP BY course_id",
        (user_id,),
    ).fetchall()
    by_source = conn.execute(
        "SELECT source, COUNT(*) AS c FROM study_notes WHERE user_id=? GROUP BY source",
        (user_id,),
    ).fetchall()
    return {
        "total": int(total or 0),
        "by_course": {r["course_id"]: int(r["c"]) for r in rows},
        "by_source": {r["source"]: int(r["c"]) for r in by_source},
    }


# ---------------------------------------------------------------- 向量索引


def _embedding_text(note: dict[str, Any]) -> str:
    parts = []
    if note.get("title"):
        parts.append(note["title"])
    parts.append(note.get("content") or "")
    return "\n".join(parts)[:400]


def build_vectorstore(reset: bool = False) -> Chroma:
    global _note_store
    from ..rag.embeddings import get_embeddings

    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    if reset and _note_store is not None:
        try:
            _note_store.delete_collection()
        except Exception:  # noqa: BLE001
            pass
        _note_store = None
    if _note_store is None:
        _note_store = Chroma(
            collection_name=COLLECTION,
            embedding_function=get_embeddings(),
            persist_directory=str(CHROMA_DIR),
        )
    return _note_store


def index_note(note: dict[str, Any]) -> bool:
    """把一条笔记写进向量库（保存后立即调用）。"""
    text = _embedding_text(note)
    if not text.strip():
        return False
    store = build_vectorstore()
    try:
        store.delete(ids=[note["id"]])
    except Exception:  # noqa: BLE001 - 首次写入时不存在
        pass
    store.add_texts(
        texts=[text],
        metadatas=[
            {
                "note_id": note["id"],
                "course_id": note["course_id"],
                "node_index": note.get("node_index") if note.get("node_index") is not None else -1,
                "anchor_seconds": note.get("anchor_seconds") or 0.0,
                "title": note.get("title") or "",
                "source": note.get("source") or "",
                # 多用户隔离的关键：向量检索时按 user_id 过滤
                "user_id": note.get("user_id") or DEFAULT_USER,
            }
        ],
        ids=[note["id"]],
    )
    return True


def index_all() -> int:
    """全量重建笔记索引。"""
    global _note_store
    notes = list_notes(limit=10000)
    try:
        build_vectorstore().delete_collection()
    except Exception:  # noqa: BLE001
        pass
    _note_store = None
    count = 0
    for n in notes:
        if index_note(n):
            count += 1
    return count


def remove_from_index(note_id: str) -> None:
    try:
        build_vectorstore().delete(ids=[note_id])
    except Exception:  # noqa: BLE001
        pass


def search_notes(
    query: str,
    course_id: str | None = None,
    top_k: int = 5,
    user_id: str = DEFAULT_USER,
) -> list[dict[str, Any]]:
    """检索笔记。**强制按 user_id 过滤**，只能搜到自己的笔记。"""
    store = build_vectorstore()
    # Chroma 的 where 单条件用 dict、多条件用 $and
    where: dict[str, Any] = {"user_id": user_id}
    if course_id:
        where = {"$and": [{"user_id": user_id}, {"course_id": course_id}]}
    try:
        # 用原始距离换算余弦相似度：对归一化向量 cos = 1 - L2²/2，是精确值。
        # relevance_scores 在 Chroma 上会算出负数并告警，所以不用它。
        pairs_raw = store.similarity_search_with_score(query, k=top_k, filter=where)
        pairs = [
            (doc, max(0.0, min(1.0, 1.0 - float(dist) / 2.0))) for doc, dist in pairs_raw
        ]
    except Exception:  # noqa: BLE001
        return []
    results = []
    for doc, score in pairs:
        note = get_note(doc.metadata.get("note_id", ""), user_id=user_id)
        if note is None:
            continue
        results.append(
            {
                "id": note["id"],
                "course_id": note["course_id"],
                "node_index": note.get("node_index"),
                "anchor_seconds": note.get("anchor_seconds"),
                "title": note.get("title") or "",
                "content": note["content"][:300],
                "source": note.get("source"),
                "source_label": note.get("source_label"),
                "created_at": note.get("created_at"),
                "score": round(float(score), 4),
            }
        )
    return results
