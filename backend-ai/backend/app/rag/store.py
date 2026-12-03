"""向量库工厂：默认 Chroma，可平滑替换为 Milvus / Qdrant。"""
from __future__ import annotations

from langchain_chroma import Chroma
from langchain_core.vectorstores import VectorStore

from ..config import CHROMA_DIR, COLLECTION_NAME

_store: Chroma | None = None


def build_vectorstore(reset: bool = False) -> Chroma:
    """构建（或复用）Chroma 向量库。

    换成 Milvus 只需要改这个函数：构造 Milvus 客户端并返回 Milvus VectorStore，
    其余检索代码（retriever.py）无需改动。
    """
    global _store
    from .embeddings import get_embeddings

    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    if reset and _store is not None:
        try:
            _store.delete_collection()
        except Exception:  # noqa: BLE001 - 集合不存在时忽略
            pass
        _store = None
    if _store is None:
        _store = Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=get_embeddings(),
            persist_directory=str(CHROMA_DIR),
        )
    return _store


def get_vectorstore() -> VectorStore:
    return build_vectorstore()
