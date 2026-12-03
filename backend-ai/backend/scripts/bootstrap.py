"""首次初始化：下载嵌入模型、切块入库、检索自检。"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import CHROMA_DIR, CHUNKS_JSON, COURSE_DIR, LLM_MODEL, ensure_dirs, resolve_model  # noqa: E402
from app.memory import store as db  # noqa: E402
from app.rag.ingest import build_index  # noqa: E402
from app.rag.retriever import hybrid_search  # noqa: E402


def main() -> int:
    ensure_dirs()
    print("=" * 60)
    print("知言 Agent · 初始化")
    print("=" * 60)
    print(f"课程语料目录: {COURSE_DIR}")
    print(f"向量库目录  : {CHROMA_DIR}")

    t0 = time.perf_counter()
    print("\n[1/3] 构建索引（首次会下载嵌入模型，约 90MB）…")
    result = build_index()
    print(f"      完成，用时 {time.perf_counter() - t0:.1f}s，切块数 = {result.get('chunks')}")

    print("\n[2/3] 检索自检")
    for query in ("什么是 RAG 的双阶段架构？", "分块为什么有硬约束", "RRF 怎么融合两路检索"):
        hits = hybrid_search(query, top_k=3)
        if not hits:
            print(f"      ✗ 「{query}」没有命中")
            return 1
        top = hits[0]
        print(f"      ✓ 「{query}」→ {top['chapter']} · {top['section']}（score={top['score']}）")

    print("\n[3/3] 环境检查")
    model = resolve_model() or LLM_MODEL
    print(f"      模型: {model or '（未配置，检查 backend/.env）'}")
    print(f"      SQLite 会话库: {db.get_conn().execute('SELECT 1').fetchone() and '可写'}")
    print(f"      切块缓存: {'存在' if CHUNKS_JSON.exists() else '缺失'}")

    print("\n初始化完成。启动服务：")
    print("  cd backend && .venv\\Scripts\\python -m uvicorn app.main:app --port 8000")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
