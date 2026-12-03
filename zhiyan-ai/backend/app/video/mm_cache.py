"""多模态分析结果缓存：同一视频 + 同一提示词只花一次钱。

为什么单独做一个模块：

  1. 成本敏感。每次调用固定约 12 万 video tokens（≈¥0.25），
     调试/重跑时反复调用同一视频是纯浪费。
  2. 两级缓存：
     - 内存缓存：同一进程内立即可用（开发调试高频命中）
     - 磁盘缓存：跨进程、跨重启有效（生产环境更重要）
  3. 只在成功时缓存。失败不缓存，避免把一次网络抖动固化成永久失败。

缓存键 = sha256(文件内容) + sha256(提示词) + 模型名
  - 文件内容而非路径：文件改名/移动不影响命中
  - 包含提示词：换提示词必须重新分析（输出会不同）
  - 包含模型名：换模型必须重新分析

磁盘布局::

    data/mm_cache/
      <file_hash[:2]>/<file_hash>/<prompt_model_hash>.json
      <file_hash[:2]>/<file_hash>.meta.json    ← 记录原始文件大小/时长等

用两级目录避免单目录下文件过多（sha256 前两位做分桶）。
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..config import DATA_DIR

log = logging.getLogger("zhiyan.mm_cache")

# 缓存根目录（可用环境变量覆盖，便于测试隔离）
CACHE_DIR = Path(os.getenv("MM_CACHE_DIR", str(DATA_DIR / "mm_cache")))

# 缓存格式版本。改动输出结构时递增，让旧缓存自然失效
CACHE_VERSION = 1


@dataclass
class CacheEntry:
    """一条缓存记录。"""

    content: str
    input_tokens: int
    output_tokens: int
    model: str
    created_at: float
    video_ref: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": CACHE_VERSION,
            "content": self.content,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "model": self.model,
            "created_at": self.created_at,
            "video_ref": self.video_ref,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "CacheEntry | None":
        if d.get("version") != CACHE_VERSION:
            return None
        return cls(
            content=str(d.get("content") or ""),
            input_tokens=int(d.get("input_tokens") or 0),
            output_tokens=int(d.get("output_tokens") or 0),
            model=str(d.get("model") or ""),
            created_at=float(d.get("created_at") or 0),
            video_ref=str(d.get("video_ref") or ""),
        )


# ---------------------------------------------------------------- 键计算


def file_digest(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    """文件内容哈希（分块读，支持大文件）。"""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def prompt_digest(prompt: str, model: str) -> str:
    """提示词 + 模型 的联合哈希。"""
    h = hashlib.sha256()
    h.update(model.encode("utf-8"))
    h.update(b"\x00")
    h.update(prompt.encode("utf-8"))
    return h.hexdigest()


# ---------------------------------------------------------------- 存储


def _entry_path(fhash: str, phash: str) -> Path:
    return CACHE_DIR / fhash[:2] / fhash / f"{phash}.json"


def get(fhash: str, phash: str, ttl: float | None = None) -> CacheEntry | None:
    """读缓存。ttl 为 None 表示永不过期（按内容哈希，结果理论上稳定）。

    读失败（文件损坏/格式变更）当作未命中，不抛异常。
    """
    p = _entry_path(fhash, phash)
    if not p.exists():
        return None
    if ttl is not None:
        age = time.time() - p.stat().st_mtime
        if age > ttl:
            log.info("缓存过期（%.0fs > %.0fs）: %s", age, ttl, p.name)
            return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        log.warning("缓存读取失败 %s: %s", p, exc)
        return None
    return CacheEntry.from_dict(data)


def put(fhash: str, phash: str, entry: CacheEntry) -> Path | None:
    """写缓存。失败不抛异常（缓存是优化项，不该影响主流程）。"""
    p = _entry_path(fhash, phash)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(entry.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8"
        )
        tmp.replace(p)   # 原子替换，避免写一半被读到
        return p
    except Exception as exc:  # noqa: BLE001
        log.warning("缓存写入失败 %s: %s", p, exc)
        return None


def invalidate(fhash: str, phash: str | None = None) -> int:
    """删除缓存。phash=None 时删掉该视频的所有缓存。返回删除条数。"""
    base = CACHE_DIR / fhash[:2] / fhash
    if not base.exists():
        return 0
    n = 0
    targets = [base / f"{phash}.json"] if phash else list(base.glob("*.json"))
    for p in targets:
        try:
            p.unlink()
            n += 1
        except OSError:
            pass
    return n


def stats() -> dict[str, Any]:
    """缓存统计：总条数、占用空间、命中分布。"""
    if not CACHE_DIR.exists():
        return {"entries": 0, "bytes": 0, "videos": 0}
    files = list(CACHE_DIR.glob("*/*/*.json"))
    total = sum(p.stat().st_size for p in files)
    videos = len({p.parent for p in files})
    return {
        "entries": len(files),
        "bytes": total,
        "mb": round(total / 1024 / 1024, 2),
        "videos": videos,
        "dir": str(CACHE_DIR),
    }


def prune(max_age_days: float = 30) -> int:
    """清理超过 max_age_days 的缓存。返回删除条数。"""
    if not CACHE_DIR.exists():
        return 0
    cutoff = time.time() - max_age_days * 86400
    n = 0
    for p in CACHE_DIR.glob("*/*/*.json"):
        try:
            if p.stat().st_mtime < cutoff:
                p.unlink()
                n += 1
        except OSError:
            pass
    return n


def clear() -> int:
    """清空所有缓存。"""
    if not CACHE_DIR.exists():
        return 0
    n = 0
    for p in CACHE_DIR.glob("*/*/*.json"):
        try:
            p.unlink()
            n += 1
        except OSError:
            pass
    return n
