"""混合检索：BM25（jieba 分词）+ Chroma 向量，RRF 融合。"""
from __future__ import annotations

import logging
import threading

import jieba
from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document

from ..config import (
    BM25_WEIGHT,
    COURSE_ID,
    RRF_K,
    TOP_K_BM25,
    TOP_K_FINAL,
    TOP_K_VECTOR,
    VECTOR_WEIGHT,
)
from .ingest import load_cached_chunks
from .store import get_vectorstore

jieba.setLogLevel(logging.WARNING)

_bm25: BM25Retriever | None = None
_bm25_lock = threading.Lock()


def _get_bm25() -> BM25Retriever:
    global _bm25
    if _bm25 is None:
        with _bm25_lock:
            if _bm25 is None:
                docs = load_cached_chunks()
                if not docs:
                    raise RuntimeError("索引尚未构建，请先运行 scripts/bootstrap.py")
                _bm25 = BM25Retriever.from_documents(
                    docs,
                    preprocess_func=jieba.lcut_for_search,
                    k=TOP_K_BM25,
                )
    return _bm25


def reset_cache() -> None:
    """索引重建后清掉内存缓存。"""
    global _bm25
    _bm25 = None


def _bm25_search(query: str, k: int) -> list[Document]:
    retriever = _get_bm25()
    retriever.k = k
    return retriever.invoke(query)


def _vector_search(query: str, k: int, course_id: str) -> list[Document]:
    store = get_vectorstore()
    pairs = store.similarity_search_with_score(query, k=k, filter={"course_id": course_id})
    return [doc for doc, _score in pairs]


def _rrf_fuse(
    ranked_lists: list[list[Document]], weights: list[float], k: int = RRF_K
) -> list[tuple[Document, float]]:
    """Reciprocal Rank Fusion：score = Σ weight / (k + rank)。"""
    scores: dict[str, float] = {}
    docs: dict[str, Document] = {}
    for docs_list, weight in zip(ranked_lists, weights):
        for rank, doc in enumerate(docs_list, start=1):
            key = doc.metadata.get("chunk_id") or doc.page_content[:64]
            docs[key] = doc
            scores[key] = scores.get(key, 0.0) + weight / (k + rank)
    ordered = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    top = ordered[0][1] if ordered else 1.0
    return [(docs[key], score / top) for key, score in ordered]


def _to_citation(doc: Document, score: float, idx: int) -> dict:
    content = doc.page_content.strip()
    snippet = content if len(content) <= 160 else content[:160] + "…"
    return {
        "idx": idx,
        "chunk_id": doc.metadata.get("chunk_id", ""),
        "chapter": doc.metadata.get("chapter", ""),
        "section": doc.metadata.get("section", ""),
        "source": doc.metadata.get("source", ""),
        "snippet": snippet,
        "content": content,
        "score": round(float(score), 4),
    }


def hybrid_search(query: str, top_k: int = TOP_K_FINAL, course_id: str = COURSE_ID) -> list[dict]:
    """返回带引用信息的命中片段列表（已 RRF 融合、去重、编号）。"""
    query = (query or "").strip()
    if not query:
        return []

    bm25_docs = _bm25_search(query, TOP_K_BM25)
    try:
        vector_docs = _vector_search(query, TOP_K_VECTOR, course_id)
    except Exception:  # noqa: BLE001 - 向量检索失败时降级为纯 BM25
        vector_docs = []

    if vector_docs:
        fused = _rrf_fuse([bm25_docs, vector_docs], [BM25_WEIGHT, VECTOR_WEIGHT])
    else:
        fused = _rrf_fuse([bm25_docs], [1.0])

    results: list[dict] = []
    seen: set[str] = set()
    for doc, score in fused:
        fingerprint = doc.page_content[:80]
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        results.append(_to_citation(doc, score, len(results) + 1))
        if len(results) >= top_k:
            break
    return results


def retrieval_mode() -> str:
    """探测当前检索模式：hybrid / bm25。"""
    try:
        get_vectorstore()
        _get_bm25()
        return "hybrid"
    except Exception:  # noqa: BLE001
        return "bm25"
