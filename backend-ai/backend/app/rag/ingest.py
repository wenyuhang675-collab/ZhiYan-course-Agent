"""课程语料切块与索引构建（幂等）。"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from ..config import (
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    CHUNKS_JSON,
    COURSE_DIR,
    COURSE_ID,
    INDEX_DIR,
    MANIFEST_JSON,
    ensure_dirs,
)
from .store import build_vectorstore

HEADERS = [("#", "chapter"), ("##", "section")]


def _file_digest(files: list[Path]) -> str:
    h = hashlib.sha256()
    for f in files:
        h.update(f.name.encode("utf-8"))
        h.update(f.read_bytes())
    return h.hexdigest()


def _make_splitter() -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", "。", "；", "！", "？", "，", " ", ""],
    )


def load_chunked_documents() -> list[Document]:
    """Markdown → 按标题切节 → 递归字符切块，保留章/节元数据。"""
    header_splitter = MarkdownHeaderTextSplitter(headers_to_split_on=HEADERS, strip_headers=False)
    text_splitter = _make_splitter()
    docs: list[Document] = []

    for path in sorted(COURSE_DIR.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        sections = header_splitter.split_text(raw)
        for sec in sections:
            chapter = sec.metadata.get("chapter", path.stem)
            section = sec.metadata.get("section", "")
            for piece in text_splitter.split_documents([sec]):
                content = piece.page_content.strip()
                if len(content) < 30:
                    continue
                chunk_id = hashlib.sha1(
                    f"{path.name}|{chapter}|{section}|{content}".encode("utf-8")
                ).hexdigest()[:16]
                docs.append(
                    Document(
                        page_content=content,
                        metadata={
                            "chunk_id": chunk_id,
                            "course_id": COURSE_ID,
                            "chapter": chapter,
                            "section": section,
                            "source": path.name,
                        },
                    )
                )
    return docs


def _dump_chunks(docs: list[Document]) -> None:
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    payload = [{"page_content": d.page_content, "metadata": d.metadata} for d in docs]
    CHUNKS_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")


def load_cached_chunks() -> list[Document]:
    if not CHUNKS_JSON.exists():
        return []
    payload = json.loads(CHUNKS_JSON.read_text(encoding="utf-8"))
    return [Document(page_content=it["page_content"], metadata=it["metadata"]) for it in payload]


def index_status() -> dict:
    chunks = load_cached_chunks()
    manifest = {}
    if MANIFEST_JSON.exists():
        try:
            manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            manifest = {}
    return {
        "chunks": len(chunks),
        "built_at": manifest.get("built_at"),
        "hash": manifest.get("hash"),
        "sources": manifest.get("sources", []),
    }


def build_index(force: bool = False) -> dict:
    """构建索引；语料未变化时直接复用。"""
    ensure_dirs()
    files = sorted(COURSE_DIR.glob("*.md"))
    if not files:
        raise RuntimeError(f"课程语料目录为空：{COURSE_DIR}")

    digest = _file_digest(files)
    manifest = {}
    if MANIFEST_JSON.exists():
        try:
            manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            manifest = {}

    if not force and manifest.get("hash") == digest and CHUNKS_JSON.exists():
        chunks = load_cached_chunks()
        store = build_vectorstore()
        try:
            existing = store._collection.count()  # noqa: SLF001 - 仅用于幂等判断
        except Exception:  # noqa: BLE001
            existing = 0
        if existing >= len(chunks) > 0:
            return {"built": False, "chunks": len(chunks), "reason": "reused", **index_status()}

    docs = load_chunked_documents()
    if not docs:
        raise RuntimeError("切块结果为空，请检查课程语料")

    _dump_chunks(docs)
    store = build_vectorstore(reset=True)
    store.add_documents(docs)

    import time

    manifest = {
        "hash": digest,
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "sources": [f.name for f in files],
        "chunks": len(docs),
    }
    MANIFEST_JSON.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"built": True, "chunks": len(docs), **manifest}
