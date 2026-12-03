"""知识点向量索引：让智能体能按语义检索到「哪一节的哪一分钟讲了什么」。

这是旁听智能体的检索基础 —— 用户问「老师说的互斥条件是什么」，
通过这里定位到具体节点，拿到时间戳，再用节点内容回答。

嵌入文本只取标题+总结+关键点+术语（约 400 字），
因为 bge-small-zh-v1.5 的上下文窗口是 512 token，超了会被静默截断。
"""
from __future__ import annotations

import logging
from typing import Any

from langchain_chroma import Chroma
from langchain_core.documents import Document

from ..config import CHROMA_DIR
from . import store as node_store

log = logging.getLogger("zhiyan.index")

COLLECTION = "video_nodes"

_store: Chroma | None = None


def _embedding_text(node: dict[str, Any]) -> str:
    """构造用于嵌入的紧凑文本（控制在 400 字内）。"""
    parts = [f"《{node.get('title', '')}》"]
    if node.get("summary"):
        parts.append(node["summary"])
    kps = node.get("key_points") or []
    if kps:
        parts.append("关键点：" + "；".join(kps[:5]))
    terms = node.get("terms") or []
    if terms:
        parts.append("术语：" + "；".join(f"{t.get('term')}（{t.get('meaning')}）" for t in terms[:4]))
    text = "\n".join(p for p in parts if p)
    return text[:400]


def build_vectorstore(reset: bool = False) -> Chroma:
    global _store
    from ..rag.embeddings import get_embeddings

    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    if reset and _store is not None:
        try:
            _store.delete_collection()
        except Exception:  # noqa: BLE001 - 集合不存在时忽略
            pass
        _store = None
    if _store is None:
        _store = Chroma(
            collection_name=COLLECTION,
            embedding_function=get_embeddings(),
            persist_directory=str(CHROMA_DIR),
        )
    return _store


def _documents(course_id: str, nodes: list[dict[str, Any]]) -> tuple[list[str], list[dict], list[str]]:
    texts, metadatas, ids = [], [], []
    for n in nodes:
        text = _embedding_text(n)
        if not text.strip():
            continue
        texts.append(text)
        metadatas.append(
            {
                "course_id": course_id,
                "node_id": node_store.node_id(course_id, n["index"]),
                "node_index": int(n["index"]),
                "title": str(n.get("title") or ""),
                "start": float(n["start"]),
                "end": float(n["end"]),
            }
        )
        ids.append(node_store.node_id(course_id, n["index"]))
    return texts, metadatas, ids


def index_course(course_id: str) -> int:
    """索引（或重建）一门课的全部知识点。"""
    nodes = node_store.list_nodes(course_id)
    if not nodes:
        return 0
    store = build_vectorstore()
    # 先删掉这门课的旧向量，避免重复
    try:
        store.delete(where={"course_id": course_id})
    except Exception:  # noqa: BLE001 - 集合为空或首次写入时忽略
        pass
    texts, metadatas, ids = _documents(course_id, nodes)
    if texts:
        store.add_texts(texts=texts, metadatas=metadatas, ids=ids)
    return len(texts)


def delete_course_index(course_id: str) -> int:
    """删除某门课的全部向量索引。

    用于「删除课程」时同步清理，否则会留下孤儿向量：
    检索时命中已删除的课程，但取节点时查不到，表现为「引用了一条不存在的内容」。

    Returns:
        删除的向量条数（Chroma 不返回精确数，这里返回尝试删除的节点数）
    """
    nodes = node_store.list_nodes(course_id)
    if not nodes:
        return 0
    store = build_vectorstore()
    try:
        store.delete(where={"course_id": course_id})
    except Exception as exc:  # noqa: BLE001
        log.warning("删除课程向量失败 course=%s: %s", course_id, exc)
        return 0
    return len(nodes)


def _course_display_names() -> dict[str, str]:
    """slug -> 更友好的展示名（课程标题）。用于避免回答里出现「《deadlock》」这种 slug。"""
    try:
        return {c["id"]: c["title"] for c in node_store.list_courses() if c.get("title")}
    except Exception:  # noqa: BLE001
        return {}


def search(
    query: str,
    course_id: str | None = None,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """语义检索知识点，返回带时间戳的结果（含课程展示名）。"""
    store = build_vectorstore()
    where = {"course_id": course_id} if course_id else None
    try:
        # 用原始距离换算余弦相似度：对归一化向量 cos = 1 - L2²/2，是精确值。
        # relevance_scores 在 Chroma 上会算出负数并告警，所以不用它。
        pairs_raw = store.similarity_search_with_score(query, k=top_k, filter=where)
        pairs = [
            (doc, max(0.0, min(1.0, 1.0 - float(dist) / 2.0))) for doc, dist in pairs_raw
        ]
    except Exception:  # noqa: BLE001 - 空集合时 Chroma 会抛错
        return []

    names = _course_display_names()
    results: list[dict[str, Any]] = []
    for doc, score in pairs:
        meta = doc.metadata
        node = node_store.get_node(meta.get("course_id", ""), int(meta.get("node_index", -1)))
        results.append(
            {
                "course_id": meta.get("course_id", ""),
                "course_title": names.get(meta.get("course_id", ""), meta.get("course_id", "")),
                "node_id": meta.get("node_id", ""),
                "node_index": int(meta.get("node_index", -1)),
                "title": meta.get("title", ""),
                "start": meta.get("start", 0.0),
                "end": meta.get("end", 0.0),
                "score": round(float(score), 4),
                "snippet": doc.page_content[:200],
                "summary": (node or {}).get("summary", ""),
                "key_points": (node or {}).get("key_points", []),
            }
        )
    return results


def index_stats() -> dict[str, Any]:
    try:
        store = build_vectorstore()
        return {"collection": COLLECTION, "count": store._collection.count()}  # noqa: SLF001
    except Exception as exc:  # noqa: BLE001
        return {"collection": COLLECTION, "count": 0, "error": f"{type(exc).__name__}: {exc}"}
