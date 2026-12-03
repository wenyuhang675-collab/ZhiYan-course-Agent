"""健康检查与学习画像接口。"""
from __future__ import annotations

import httpx
from fastapi import APIRouter, Header, Request

from ..config import LLM_API_KEY, LLM_BASE_URL
from ..memory import store as db
from ..rag.retriever import retrieval_mode

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
async def health(request: Request) -> dict:
    app = request.app
    llm_ok = False
    llm_error = ""
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.get(
                f"{LLM_BASE_URL}/models",
                headers={"Authorization": f"Bearer {LLM_API_KEY}"},
            )
            llm_ok = resp.status_code == 200
            if not llm_ok:
                llm_error = f"HTTP {resp.status_code}"
    except Exception as exc:  # noqa: BLE001
        llm_error = f"{type(exc).__name__}: {exc}"

    status = getattr(app.state, "index_status", {}) or {}
    return {
        "ok": llm_ok and bool(status.get("chunks")),
        "llm": {"ok": llm_ok, "model": getattr(app.state, "model_name", ""), "error": llm_error},
        "retrieval": {"mode": retrieval_mode(), "backend": "chroma", "dim": 512},
        "index": {
            "chunks": status.get("chunks", 0),
            "built_at": status.get("built_at"),
            "error": status.get("error", ""),
        },
        "embedding": {"model": "BAAI/bge-small-zh-v1.5", "dim": 512},
    }


@router.get("/profile")
async def get_profile(x_user_id: str | None = Header(None)) -> dict:
    uid = (x_user_id or "").strip() or "local"
    return {"profile": db.get_profile(user_id=uid), "user_id": uid}


@router.delete("/profile")
async def clear_profile(x_user_id: str | None = Header(None)) -> dict:
    uid = (x_user_id or "").strip() or "local"
    db.clear_profile(user_id=uid)
    return {"profile": {}, "user_id": uid}
