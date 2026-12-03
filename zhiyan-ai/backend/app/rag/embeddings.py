"""本地中文嵌入：fastembed(ONNX) + BAAI/bge-small-zh-v1.5。"""
from __future__ import annotations

import os

# huggingface_hub 的 Xet 传输层在部分 Windows 环境下无法创建临时文件
# （OSError: I/O error 拒绝访问 os error 5），必须在导入/下载前禁用。
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
# 国内网络可用镜像加速；已在 .env 中配置时以 .env 为准。
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

import threading
from typing import Iterable

from langchain_core.embeddings import Embeddings

from ..config import DATA_DIR, EMBEDDING_MODEL

# bge 中文模型推荐的检索指令前缀
BGE_QUERY_INSTRUCTION = "为这个句子生成表示以用于检索相关文章："

_model = None
_model_lock = threading.Lock()


def _get_model():
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                from fastembed import TextEmbedding

                cache_dir = DATA_DIR / "models"
                cache_dir.mkdir(parents=True, exist_ok=True)

                # 优先使用本地已下载的模型目录，完全离线，避免重复联网与 Xet 问题。
                local_model = cache_dir / "bge-small-zh-v1.5"
                if local_model.exists() and (local_model / "model_optimized.onnx").exists():
                    _model = TextEmbedding(model_name=EMBEDDING_MODEL, specific_model_path=str(local_model))
                else:
                    _model = TextEmbedding(model_name=EMBEDDING_MODEL, cache_dir=str(cache_dir))
    return _model


class FastEmbedEmbeddings(Embeddings):
    """把 fastembed 包装成 LangChain 的 Embeddings 接口。"""

    def __init__(self, model_name: str = EMBEDDING_MODEL) -> None:
        self.model_name = model_name

    def embed_documents(self, texts: Iterable[str]) -> list[list[float]]:
        vectors = _get_model().embed(list(texts))
        return [v.tolist() for v in vectors]

    def embed_query(self, text: str) -> list[float]:
        model = _get_model()
        if hasattr(model, "query_embed"):
            return next(iter(model.query_embed([BGE_QUERY_INSTRUCTION + text]))).tolist()
        return next(iter(model.embed([text]))).tolist()


_embeddings: FastEmbedEmbeddings | None = None


def get_embeddings() -> FastEmbedEmbeddings:
    global _embeddings
    if _embeddings is None:
        _embeddings = FastEmbedEmbeddings()
    return _embeddings


def embedding_dim() -> int:
    return len(get_embeddings().embed_query("维度探测"))
