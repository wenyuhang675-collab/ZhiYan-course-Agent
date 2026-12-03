"""大模型接入：本地 OpenAI 兼容网关（LangChain ChatOpenAI）。"""
from __future__ import annotations

import threading

from langchain_openai import ChatOpenAI

from ..config import LLM_API_KEY, LLM_BASE_URL, resolve_model

_llm: ChatOpenAI | None = None
_lock = threading.Lock()


def get_chat_model(temperature: float = 0.3, streaming: bool = True) -> ChatOpenAI:
    """返回 ChatOpenAI 实例；model 为空时向网关自动探测。"""
    global _llm
    if temperature == 0.3 and streaming and _llm is not None:
        return _llm
    model = resolve_model()
    if not model:
        raise RuntimeError(
            "无法确定模型：请检查 LLM_BASE_URL / LLM_API_KEY，或在 .env 中显式设置 LLM_MODEL"
        )
    client = ChatOpenAI(
        model=model,
        base_url=LLM_BASE_URL,
        api_key=LLM_API_KEY,
        temperature=temperature,
        streaming=streaming,
        timeout=120,
        max_retries=1,
    )
    if temperature == 0.3 and streaming:
        with _lock:
            if _llm is None:
                _llm = client
        return _llm
    return client


def llm_model_name() -> str:
    return resolve_model() or "(未配置)"


async def probe_llm(timeout: float = 20.0) -> tuple[bool, str]:
    """探活：解析开始前先确认网关真的能出字。

    为什么需要：视频解析是 10 分钟级的重任务，OCR/ASR 要跑很久。
    如果网关挂了，原来的代码要等跑到最后一步「结构化」才发现，
    而且**还不报错**（降级文案把失败吞掉了），结果是资产标 READY 但所有总结都是空的。
    提前一次 1 行的小请求，几秒就能判断，失败直接中止，不浪费十分钟。
    """
    import asyncio

    try:
        llm = get_chat_model(temperature=0.0, streaming=False)
    except Exception as exc:  # noqa: BLE001
        return False, f"创建模型客户端失败: {type(exc).__name__}: {exc}"
    try:
        resp = await asyncio.wait_for(llm.ainvoke("回复一个字：好"), timeout=timeout)
    except asyncio.TimeoutError:
        return False, f"网关响应超时（>{timeout:.0f}s）"
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}: {exc}"
    text = resp.content if isinstance(resp.content, str) else str(resp.content)
    if not text.strip():
        return False, "网关返回空内容"
    return True, text.strip()[:40]
