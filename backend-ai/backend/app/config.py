"""知言 Agent 后端配置。"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

APP_DIR = BACKEND_DIR / "app"
DATA_DIR = APP_DIR / "data"
COURSE_ID = os.getenv("COURSE_ID", "all-in-rag")
COURSE_DIR = DATA_DIR / "courses" / COURSE_ID
INDEX_DIR = DATA_DIR / "index"
CHROMA_DIR = DATA_DIR / "chroma"
DB_PATH = DATA_DIR / "zhiyan.db"
CHECKPOINT_PATH = DATA_DIR / "checkpoints.sqlite"
CHUNKS_JSON = INDEX_DIR / "chunks.json"
MANIFEST_JSON = INDEX_DIR / "manifest.json"

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://127.0.0.1:8326/v1").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "").strip()
LLM_MODEL_FALLBACKS = os.getenv("LLM_MODEL_FALLBACKS", "").strip()
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-zh-v1.5")

# ---------------------------------------------------------------- 多模态（DashScope）
# 实测（2026-12-03）：本账号下只有 qwen3-vl-plus 可用，
# qwen-vl-max / qwen-vl-plus 均返回 404 Model not exist。
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "").strip()
DASHSCOPE_VL_MODEL = os.getenv("DASHSCOPE_VL_MODEL", "qwen3-vl-plus").strip()
# 上传凭证有效期实测 300 秒，留 30 秒余量再判定过期
DASHSCOPE_URL_TTL_SECONDS = int(os.getenv("DASHSCOPE_URL_TTL_SECONDS", "270"))
# 单次分析输出上限。
# 实测：19 分钟视频要输出 8 个结构化节点（每节点约 400 tokens），
# 2000 会在第 2 个节点就被截断；8192 是 qwen3-vl-plus 的常用上限。
DASHSCOPE_MAX_TOKENS = int(os.getenv("DASHSCOPE_MAX_TOKENS", "8192"))
# 是否启用多模态（false 时回退纯 OCR/ASR）
MULTIMODAL_ENABLED = os.getenv("MULTIMODAL_ENABLED", "true").lower() in ("1", "true", "yes")

# ---------------------------------------------------------------- 解析模式
# cloud —— 云端多模态整段解析（默认，约 47s，失败即停不回退）
# local —— 本地 OCR+ASR 管线（约 420s，仅作应急/对照，已弃用）
#
# 2026-12-03 起默认 cloud：本地 ASR 在 CPU 上 319s 是整条链路瓶颈。
# 不回退是本项目的明确决策——回退会把「失败」变成「慢 10 倍的成功」。
PARSE_MODE = os.getenv("PARSE_MODE", "cloud").strip().lower()

COLLECTION_NAME = "course_chunks"
CHUNK_SIZE = 400
CHUNK_OVERLAP = 80
TOP_K_VECTOR = 20
TOP_K_BM25 = 20
TOP_K_FINAL = 5
RRF_K = 60
BM25_WEIGHT = 0.4
VECTOR_WEIGHT = 0.6
MAX_TOOL_ROUNDS = 4
MAX_HISTORY_MESSAGES = 12
SUMMARY_TRIGGER = 14


def ensure_dirs() -> None:
    for d in (DATA_DIR, INDEX_DIR, CHROMA_DIR, COURSE_DIR):
        d.mkdir(parents=True, exist_ok=True)


_resolved_model: str | None = None


def resolve_model() -> str:
    """返回要使用的模型名；LLM_MODEL 为空时向网关探测第一个可用模型。"""
    global _resolved_model
    if LLM_MODEL:
        return LLM_MODEL
    if _resolved_model:
        return _resolved_model
    import httpx

    try:
        with httpx.Client(timeout=10) as client:
            resp = client.get(
                f"{LLM_BASE_URL}/models",
                headers={"Authorization": f"Bearer {LLM_API_KEY}"},
            )
            resp.raise_for_status()
            models = [m["id"] for m in resp.json().get("data", [])]
            if models:
                _resolved_model = models[0]
                return _resolved_model
    except Exception:  # noqa: BLE001 - 探测失败时退化为空，由调用方报错
        pass
    return ""
