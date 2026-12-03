"""多模态视频理解：DashScope qwen3-vl-plus + 本地文件上传到 DashScope 临时 OSS。

为什么是这条路（2026-12-03 实测结论，详见 docs/25-多模态实测报告.md）：

  1. **不需要自己买 OSS**。`check_and_upload_local()` 向 DashScope 换取临时上传凭证，
     文件进的是平台自己的桶 `dashscope-file-mgr`，不是你账号下的 OSS。
  2. **凭证只有 5 分钟有效期**（实测 expire_in_seconds=300），上传后必须立刻分析。
  3. **`aigroup-video-mcp` 不可用**：它把 `oss://` 当本地路径做 os.path.exists() 校验，
     而 `oss://` 只能在 DashScope 内部解析、换不成公网 URL。所以这里直接调 SDK。
  4. **默认模型要显式指定**：本账号 qwen-vl-max 返回 404，只有 qwen3-vl-plus 可用。

实测数据（42MB / 19 分钟课程视频）：
  上传 15.3 秒 → 分析 48.6 秒 → 共约 64 秒；视频 token 约 12 万。
"""
from __future__ import annotations

import hashlib
import logging
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..config import (
    DASHSCOPE_API_KEY,
    DASHSCOPE_MAX_TOKENS,
    DASHSCOPE_URL_TTL_SECONDS,
    DASHSCOPE_VL_MODEL,
    MULTIMODAL_ENABLED,
)

log = logging.getLogger("zhiyan.multimodal")

# DashScope 单文件上限（实测 policy 里 content-length-range 上限 1GB）
MAX_UPLOAD_BYTES = 1024 * 1024 * 1024

# ---------------------------------------------------------------- 超时与重试
# 实测：19 分钟视频正常分析 25~50 秒；遇到过一次卡 1818 秒（网络抖动）。
# 所以单次调用给 180 秒上限，超时就重试——正常情况远用不满。
CALL_TIMEOUT_SEC = int(os.getenv("MM_CALL_TIMEOUT", "180"))
# 首次 + 最多重试 3 次
MAX_RETRIES = int(os.getenv("MM_MAX_RETRIES", "3"))
# 退避秒数（指数增长，避免打爆上游）
RETRY_BACKOFF = [3, 8, 20]
# 这些状态码值得重试：429 限流、500/502/503/504 上游故障
RETRYABLE_CODES = {429, 500, 502, 503, 504}


class MultimodalError(RuntimeError):
    """多模态调用失败的统一异常（上层据此降级到 OCR/ASR）。"""


@dataclass
class AnalysisResult:
    """一次视频分析的结果。"""

    ok: bool
    content: str = ""
    error: str = ""
    model: str = ""
    video_ref: str = ""
    duration_sec: float = 0.0
    upload_sec: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    # 原始 usage，便于事后核对成本
    usage: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "content": self.content,
            "error": self.error,
            "model": self.model,
            "video_ref": self.video_ref,
            "duration_sec": self.duration_sec,
            "upload_sec": self.upload_sec,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "usage": self.usage,
        }


def is_available() -> bool:
    """多模态是否可用（有 key 且未关闭）。"""
    return bool(MULTIMODAL_ENABLED and DASHSCOPE_API_KEY)


class DashScopeVideoClient:
    """把本地视频喂给 qwen3-vl-plus 做整段理解。

    用法::

        client = DashScopeVideoClient()
        result = client.analyze("path/to/video.mp4", "这个视频讲了什么")
        if result.ok:
            print(result.content)

    线程安全性：内部持有一个 dashscope Client，httpx 连接池非线程安全，
    因此每个实例只在单一 worker 内使用；多线程场景请各线程 new 一个。
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        max_tokens: int | None = None,
    ) -> None:
        self.api_key = (api_key or DASHSCOPE_API_KEY).strip()
        self.model = (model or DASHSCOPE_VL_MODEL).strip()
        self.max_tokens = max_tokens or DASHSCOPE_MAX_TOKENS
        self._client = None
        # file_hash -> (oss_url, uploaded_at)
        self._upload_cache: dict[str, tuple[str, float]] = {}

        if not self.api_key:
            raise MultimodalError(
                "缺少 DASHSCOPE_API_KEY，无法使用多模态。请在 backend/.env 中配置。"
            )

    # ---------------------------------------------------------------- 内部

    def _sdk_client(self):
        """懒加载 dashscope Client（timeout 设大，上传/推理都慢）。"""
        if self._client is None:
            from dashscope import Client

            self._client = Client(api_key=self.api_key, timeout=3600)
        return self._client

    @staticmethod
    def _file_digest(path: Path) -> str:
        """文件指纹，用于上传缓存（避免同一文件重复上传）。"""
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()

    def _cached_ref(self, digest: str) -> str | None:
        """取缓存里的 oss:// 地址；超过凭证有效期就视为失效。"""
        hit = self._upload_cache.get(digest)
        if not hit:
            return None
        url, uploaded_at = hit
        if time.time() - uploaded_at > DASHSCOPE_URL_TTL_SECONDS:
            self._upload_cache.pop(digest, None)
            log.info("上传缓存已过期（超过 %ss），将重新上传", DASHSCOPE_URL_TTL_SECONDS)
            return None
        return url

    def upload(self, video_path: str | Path) -> tuple[str, float]:
        """把本地视频传到 DashScope 临时 OSS，返回 (oss:// 地址, 耗时秒数)。

        注意：上传凭证有效期实测只有 5 分钟，拿到地址后应尽快分析。
        """
        p = Path(video_path)
        if not p.exists():
            raise MultimodalError(f"视频不存在: {p}")
        size = p.stat().st_size
        if size > MAX_UPLOAD_BYTES:
            raise MultimodalError(
                f"视频过大 {size / 1024 / 1024:.0f}MB，超过 DashScope 上限 "
                f"{MAX_UPLOAD_BYTES // 1024 // 1024}MB，请先分段"
            )

        digest = self._file_digest(p)
        cached = self._cached_ref(digest)
        if cached:
            log.info("复用上传缓存: %s", cached[:80])
            return cached, 0.0

        from dashscope.resources._oss_upload import check_and_upload_local

        t0 = time.time()
        try:
            # 关键：必须传 client 实例，传 None 会 AttributeError（源码里要用 client.transport）
            uploaded, url, _cert = check_and_upload_local(
                self._sdk_client(), self.model, str(p), api_key=self.api_key
            )
        except Exception as exc:  # noqa: BLE001
            raise MultimodalError(f"上传失败: {type(exc).__name__}: {exc}") from exc

        if not uploaded or not url.startswith("oss://"):
            raise MultimodalError(f"上传返回异常结果: {url!r}")

        elapsed = time.time() - t0
        self._upload_cache[digest] = (url, time.time())
        log.info(
            "上传成功 %.1fs  %.1fMB  %.2fMB/s  %s",
            elapsed, size / 1024 / 1024,
            size / 1024 / 1024 / max(elapsed, 0.01), url[:80],
        )
        return url, elapsed

    # ---------------------------------------------------------------- 对外

    def analyze(
        self,
        video_path: str | Path,
        prompt: str,
        fps: float | None = None,
        use_cache: bool = True,
    ) -> AnalysisResult:
        """分析整段视频。失败抛 MultimodalError，由上层决定是否降级。

        Args:
            video_path: 本地视频路径。也接受已上传的 ``oss://`` 地址（跳过上传）。
            prompt: 分析提示词。
            fps: 采样帧率。实测服务端不认这个参数（传了反而略贵），保留仅为兼容。
            use_cache: 是否使用结果缓存。命中时零成本、零延迟。

        缓存键 = 文件内容哈希 + 提示词哈希 + 模型名。
        只在成功时写入，失败不缓存。
        """
        ref = str(video_path)
        upload_sec = 0.0

        # ── 缓存查询（在上传之前，命中就连上传都省了）──
        fhash = phash = ""
        if use_cache and not ref.startswith("oss://"):
            try:
                from . import mm_cache

                fhash = mm_cache.file_digest(video_path)
                phash = mm_cache.prompt_digest(prompt, self.model)
                hit = mm_cache.get(fhash, phash)
                if hit is not None:
                    log.info(
                        "缓存命中（省 %.0f tokens ≈ ¥%.2f）: %s",
                        hit.input_tokens, hit.input_tokens * 0.002 / 1000,
                        hit.content[:60],
                    )
                    return AnalysisResult(
                        ok=True,
                        content=hit.content,
                        model=hit.model or self.model,
                        video_ref=hit.video_ref,
                        duration_sec=0.0,
                        upload_sec=0.0,
                        input_tokens=0,      # 本次实际没花 token
                        output_tokens=0,
                        usage={"cache_hit": True, "saved_tokens": hit.input_tokens},
                    )
            except Exception as exc:  # noqa: BLE001 - 缓存失败不影响主流程
                log.warning("缓存查询失败，走正常流程: %s", exc)

        if not ref.startswith("oss://"):
            try:
                ref, upload_sec = self.upload(video_path)
            except MultimodalError:
                raise
        else:
            # 传入的已是 oss://，但要校验它是否还在有效期内
            log.info("使用外部传入的 oss 地址: %s", ref[:80])

        from dashscope import MultiModalConversation

        messages = [{"role": "user", "content": [{"video": ref}, {"text": prompt}]}]
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "api_key": self.api_key,
            "max_tokens": self.max_tokens,
            "timeout": CALL_TIMEOUT_SEC,
        }
        if fps is not None:
            # 官方支持通过 fps 控制抽帧密度（字段在 messages 的 video 对象上）
            messages[0]["content"][0]["fps"] = fps
            kwargs["messages"] = messages

        # ── 带超时与重试的调用 ──
        # 实测教训：有一次调用卡了 1818 秒才返回（网络抖动），
        # 之后同一请求只要 31 秒。没有超时就会让整条解析管线看起来"死掉"。
        resp, elapsed, attempts = self._call_with_retry(kwargs)

        if resp.status_code != 200:
            raise MultimodalError(
                f"模型返回 {resp.status_code}: {resp.message}（重试 {attempts} 次）"
            )

        try:
            raw = resp.output["choices"][0]["message"]["content"]
            text = (
                "".join(part.get("text", "") for part in raw)
                if isinstance(raw, list)
                else str(raw)
            )
        except Exception as exc:  # noqa: BLE001
            raise MultimodalError(f"解析响应结构失败: {exc}") from exc

        usage = dict(resp.usage or {})
        input_tokens = int(usage.get("input_tokens") or 0)
        output_tokens = int(usage.get("output_tokens") or 0)

        log.info(
            "分析完成 %.1fs tokens in/out = %d/%d 重试 %d 次 model=%s",
            elapsed, input_tokens, output_tokens, attempts, self.model,
        )

        content = text.strip()

        # ── 写入缓存（只在成功且内容非空时）──
        if use_cache and fhash and phash and content:
            try:
                from . import mm_cache

                mm_cache.put(
                    fhash,
                    phash,
                    mm_cache.CacheEntry(
                        content=content,
                        input_tokens=input_tokens,
                        output_tokens=output_tokens,
                        model=self.model,
                        created_at=time.time(),
                        video_ref=ref,
                    ),
                )
            except Exception as exc:  # noqa: BLE001
                log.warning("写缓存失败（不影响结果）: %s", exc)

        return AnalysisResult(
            ok=True,
            content=content,
            model=self.model,
            video_ref=ref,
            duration_sec=elapsed,
            upload_sec=upload_sec,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            usage=usage,
        )

    def _call_with_retry(self, kwargs):
        """调用模型，带超时、重试与指数退避。

        为什么需要：实测遇到过一次调用卡 1818 秒才返回（正常 31 秒）。
        没有超时+重试的话，一次网络抖动就会让整个解析任务"看起来死了"。

        重试策略：
          - 只重试「疑似瞬时问题」：超时、连接错误、429、5xx
          - 不重试 4xx（模型不存在、参数错误、鉴权失败）——重试也没用，只会浪费钱
          - 指数退避：3s → 8s → 20s

        返回 (response, 耗时秒, 实际重试次数)。
        """
        from dashscope import MultiModalConversation

        last_exc = None
        last_resp = None
        t0 = time.time()

        for attempt in range(1, MAX_RETRIES + 2):   # 首次 + 最多 MAX_RETRIES 次重试
            try:
                resp = MultiModalConversation.call(**kwargs)
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt <= MAX_RETRIES:
                    wait = RETRY_BACKOFF[min(attempt - 1, len(RETRY_BACKOFF) - 1)]
                    log.warning(
                        "调用异常（第 %d 次）：%s，%.0fs 后重试",
                        attempt, type(exc).__name__, wait,
                    )
                    time.sleep(wait)
                    continue
                raise MultimodalError(
                    f"调用失败（已重试 {attempt - 1} 次）: {type(exc).__name__}: {exc}"
                ) from exc

            last_resp = resp
            code = resp.status_code

            if code == 200:
                return resp, time.time() - t0, attempt - 1

            # 可重试的状态码：限流与上游故障
            if code in RETRYABLE_CODES and attempt <= MAX_RETRIES:
                wait = RETRY_BACKOFF[min(attempt - 1, len(RETRY_BACKOFF) - 1)]
                log.warning(
                    "调用返回 %d（%s），%.0fs 后重试（第 %d 次）",
                    code, str(resp.message)[:60], wait, attempt,
                )
                time.sleep(wait)
                continue

            # 不可重试（4xx 参数/鉴权问题），直接返回让上层处理
            return resp, time.time() - t0, attempt - 1

        if last_resp is not None:
            return last_resp, time.time() - t0, MAX_RETRIES
        raise MultimodalError(
            f"调用失败: {type(last_exc).__name__ if last_exc else 'Unknown'}: {last_exc}"
        )

    def probe(self) -> dict[str, Any]:
        """探测 key + 模型是否可用，不消耗视频 token。

        做法：向上传凭证接口发一次 GET。这个接口只验证 key 与模型名是否匹配，
        不产生推理费用，也不消耗视频额度。

        坑：别用 Generation.call 去探视觉模型——实测返回 400 "url error"，
        因为 Generation 是纯文本接口，不认视觉模型名。
        """
        try:
            from dashscope import Client

            client = Client(api_key=self.api_key, timeout=30)
            resp = client.transport.request(
                "GET",
                "/uploads",
                params={"action": "getPolicy", "model": self.model},
                api_key=self.api_key,
            )
            ok = resp.status_code == 200
            body: dict[str, Any] = {}
            if ok:
                try:
                    data = resp.json().get("data") or {}
                    body = {
                        "upload_host": data.get("upload_host"),
                        "expire_in_seconds": data.get("expire_in_seconds"),
                        "max_file_size_mb": data.get("max_file_size_mb"),
                    }
                except Exception:  # noqa: BLE001
                    pass
            return {
                "available": ok,
                "model": self.model,
                "status_code": resp.status_code,
                "message": "" if ok else resp.text[:200],
                **body,
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "available": False,
                "model": self.model,
                "error": f"{type(exc).__name__}: {exc}",
            }


# ---------------------------------------------------------------- 便捷入口

_default_client: DashScopeVideoClient | None = None


def get_client() -> DashScopeVideoClient:
    """进程内单例（避免重复建连接池）。"""
    global _default_client
    if _default_client is None:
        _default_client = DashScopeVideoClient()
    return _default_client


def analyze_video(
    video_path: str | Path, prompt: str, fps: float | None = None
) -> AnalysisResult:
    """一行调用：分析一个本地视频。"""
    if not is_available():
        raise MultimodalError(
            "多模态未启用：请设置 DASHSCOPE_API_KEY 且 MULTIMODAL_ENABLED=true"
        )
    return get_client().analyze(video_path, prompt, fps=fps)


# ---------------------------------------------------------------- 提示词

# 让模型直接输出结构化知识点，省掉一次 LLM 结构化调用
STRUCTURE_PROMPT = """你是课程助教，正在把一段课程视频整理成知识点。

要求：
1. 按时间顺序切成若干知识点，每个知识点给出：起止时间（mm:ss）、标题、2-3 句总结、3-5 条关键点
2. 区分两类信息：
   - 课件上写的（考点原文，权威）
   - 老师额外讲的（例子、强调、延伸）
3. 如果画面里有图示，请描述图示表达的关系（例如"P1 等 P2 的筷子，形成循环"），
   这部分文字识别不出来，只有你能看到
4. 只输出 JSON，不要任何解释。格式：
{{
  "nodes": [
    {{
      "start": "00:00",
      "end": "02:59",
      "title": "...",
      "summary": "...",
      "key_points": ["...", "..."],
      "slide_points": ["..."],
      "teacher_additions": ["..."],
      "visual_relations": "..."
    }}
  ]
}}
"""
