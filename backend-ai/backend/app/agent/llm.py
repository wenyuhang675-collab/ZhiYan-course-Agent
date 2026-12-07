"""大模型接入：本地 OpenAI 兼容网关（LangChain ChatOpenAI）。"""
from __future__ import annotations

import asyncio
import logging
import re
import threading
from typing import Any

from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI

from ..config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL_FALLBACKS, resolve_model

logger = logging.getLogger("zhiyan.llm")

_llm: ChatOpenAI | None = None
_lock = threading.Lock()


def get_chat_model(
    temperature: float = 0.3, streaming: bool = True, model: str | None = None
) -> ChatOpenAI:
    """返回 ChatOpenAI 实例；model 为空时向网关自动探测。

    注意：显式传 model 时不走单例缓存（降级链需要不同模型实例）。
    """
    global _llm
    if model is None and temperature == 0.3 and streaming and _llm is not None:
        return _llm
    selected = model or resolve_model()
    if not selected:
        raise RuntimeError("无法确定模型：请检查 LLM_BASE_URL / LLM_API_KEY，或设置 LLM_MODEL")
    client = ChatOpenAI(
        model=selected, base_url=LLM_BASE_URL, api_key=LLM_API_KEY,
        temperature=temperature, streaming=streaming, timeout=120, max_retries=1,
    )
    if model is None and temperature == 0.3 and streaming:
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


# ---------------------------------------------------------------- 失败兜底：重试 + 模型降级

def _is_retryable(exc: Exception) -> bool:
    """401/403 是 key 或权限问题，换模型也没用，永不重试。"""
    text = f"{type(exc).__name__}: {exc}".lower()
    if "401" in text or "403" in text:
        return False
    if "429" in text or re.search(r"\b5\d{2}\b", text):
        return True
    return any(token in text for token in (
        "timeout", "timed out", "connection", "connect", "unavailable", "overloaded",
    ))


def fallback_chain() -> list[str]:
    """返回模型降级候选链；主模型来自配置，备用模型只取确实不同的。"""
    primary = resolve_model()
    extras = [m.strip() for m in LLM_MODEL_FALLBACKS.split(",") if m.strip()]
    chain = [primary]
    for m in extras:
        if m not in chain:
            chain.append(m)
    return chain


async def invoke_with_fallback(
    message: str | list,
    chain: list[str] | None = None,
    backoff: list[float] | None = None,
    *,
    model_factory: Any | None = None,
    **kwargs: Any,
) -> AIMessage:
    """依次尝试候选模型；只对可重试错误降级；全部失败抛最后一个异常。

    降级成功时把实际用的模型名写到返回消息的 additional_kwargs，
    chat.py 据此发 fallback 事件显式告知用户（不静默）。

    model_factory 存在时用它构造模型（Task 2 可绑定工具）；
    否则走 get_chat_model。每个模型先用完自己的重试额度，
    再降级到链中的下一个模型。
    """
    chain = chain or fallback_chain()
    backoff = backoff if backoff is not None else [0.5, 1.0]
    last_exc: Exception | None = None

    for idx, model_name in enumerate(chain):
        if model_factory is not None:
            model = model_factory(model_name)
        else:
            model = get_chat_model(
                temperature=kwargs.get("temperature", 0.3),
                streaming=False,
                model=model_name,
            )
        for attempt in range(len(backoff) + 1):
            try:
                resp = await model.ainvoke(message)
                # 测试与调用方需要知道实际出字的模型：真实 AIMessage 无 model_name，
                # 这里显式补上（降级场景与 chat.py 的 fallback 事件都依赖它）。
                resp.model_name = model_name
                if idx > 0:
                    resp.additional_kwargs = dict(getattr(resp, "additional_kwargs", {}) or {})
                    resp.additional_kwargs["_fallback_from"] = chain[0]
                    resp.additional_kwargs["_fallback_to"] = model_name
                return resp
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                logger.warning("模型 %s 调用失败，将重试或降级: %s", model_name, exc)
                if not _is_retryable(exc):
                    raise
                if attempt < len(backoff):
                    await asyncio.sleep(backoff[attempt])

    raise last_exc
