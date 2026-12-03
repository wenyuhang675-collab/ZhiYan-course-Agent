"""FastAPI 应用入口。"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

import aiosqlite
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from .agent.graph import build_graph
from .agent.summary_graph import build_summary_graph
from .api import assets, chat, course_chat, courses, notes, quiz, sessions, system
from .config import CHECKPOINT_PATH, LLM_MODEL, ensure_dirs, resolve_model
from .memory import store as db
from .rag.ingest import build_index, index_status
from .rag.retriever import reset_cache

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
log = logging.getLogger("zhiyan")


def _log_config_warnings() -> None:
    """启动时检查关键配置，缺什么就明确告警。

    <p>为什么要在启动时检查：缺 DASHSCOPE_API_KEY 时服务本身能正常启动，
    但用户点「开始解析」才会失败。没有提示的话，会以为是代码坏了，
    实际是配置没填。这里在启动日志里直接说清楚。
    """
    from .config import (
        DASHSCOPE_API_KEY,
        DASHSCOPE_VL_MODEL,
        MULTIMODAL_ENABLED,
        PARSE_MODE,
    )

    log.info(
        "解析配置｜PARSE_MODE=%s｜多模态=%s｜模型=%s",
        PARSE_MODE, "开" if MULTIMODAL_ENABLED else "关", DASHSCOPE_VL_MODEL,
    )

    if PARSE_MODE == "cloud" and not MULTIMODAL_ENABLED:
        log.warning(
            "PARSE_MODE=cloud 但 MULTIMODAL_ENABLED=false —— 所有解析都会失败。"
            "要么打开 MULTIMODAL_ENABLED，要么改 PARSE_MODE=local。"
        )
    elif PARSE_MODE == "cloud" and not DASHSCOPE_API_KEY:
        log.warning(
            "未配置 DASHSCOPE_API_KEY —— 云端解析不可用，"
            "上传视频后点「开始解析」会报错。请在 backend-ai/backend/.env 里补上，"
            "或设置同名环境变量后重启服务。"
        )
    elif PARSE_MODE == "local":
        log.warning("PARSE_MODE=local —— 走本地 OCR+ASR 管线，约 420 秒/视频。")


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_dirs()
    db.get_conn()

    log.info("正在构建/复用课程索引…")
    try:
        result = await asyncio.to_thread(build_index)
        reset_cache()
        app.state.index_status = {**index_status(), **result}
    except Exception as exc:  # noqa: BLE001 - 索引失败不阻断服务，健康检查里可见
        log.exception("索引构建失败")
        app.state.index_status = {"error": f"{type(exc).__name__}: {exc}", "chunks": 0}
    app.state.index_chunks = app.state.index_status.get("chunks", 0)

    # 配置自检：启动时就把「缺 key」这类问题暴露出来，
    # 而不是等用户点了「开始解析」才报错（2026-12-03 加）。
    _log_config_warnings()

    app.state.model_name = resolve_model() or LLM_MODEL or "(未配置)"

    conn = await aiosqlite.connect(str(CHECKPOINT_PATH))
    saver = AsyncSqliteSaver(conn)
    try:
        await saver.asetup()
    except Exception:  # noqa: BLE001 - 老版本无 asetup
        pass
    app.state.checkpointer = saver
    app.state.checkpoint_conn = conn
    app.state.graph = build_graph(saver)
    app.state.summary_graph = build_summary_graph(saver)

    log.info("知言 Agent 就绪｜模型=%s｜索引块=%s", app.state.model_name, app.state.index_chunks)
    try:
        yield
    finally:
        await conn.close()


app = FastAPI(title="知言 Agent", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(sessions.router)
app.include_router(system.router)
app.include_router(quiz.router)
app.include_router(courses.router)
app.include_router(course_chat.router)
app.include_router(notes.router)
app.include_router(assets.router)


@app.get("/")
async def root() -> dict:
    return {"name": "知言 Agent", "docs": "/docs", "health": "/api/health"}
