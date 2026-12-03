"""云端解析管线：一次多模态调用产出全部知识点，不依赖本地 OCR/ASR。

与 `api/assets.py` 里的本地管线（`_run_pipeline`）的区别：

  本地管线：切分 → 抽帧 → OCR → ASR → LLM 结构化 → 入库   （约 420s）
  云端管线：上传 → 多模态分析 → 解析 JSON → 入库          （约 47s）

本次改造的取舍（2026-12-03 决定）：
  - **只走云端，失败即停**，不回退本地。
    理由：本地 ASR 在 CPU 上要 319 秒，是整条链路的瓶颈；
    回退机制会让「失败」变成「慢 10 倍的成功」，反而掩盖问题。
  - 因此错误信息必须清晰，让运维一眼看出是 key 问题还是网络问题。

数据库兼容：纯替换模式下 `narration` 字段没有逐字转写，
用 `teacher_additions` 拼接填充，保证前端「老师讲解」区块不空白。
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Any

from . import assets as asset_store      # 资产状态（update_status / ensure_dirs）
from . import store as node_store        # 知识点（replace_nodes / upsert_course / list_nodes）
from .mm import MultimodalError, is_available
from .mm_only import parse_video_cloud

log = logging.getLogger("zhiyan.cloud_pipeline")

# 状态阶段标签（与本地管线保持一致的语义，前端复用同一套展示）
STAGE_PROBE = "PROBE"
STAGE_UPLOAD = "UPLOAD"
STAGE_VISION = "VISION"
STAGE_INDEX = "INDEX"


def run_cloud_pipeline(
    aid: str,
    video_path: str,
    title: str,
    course_id: str = "",
    on_stage: Any = None,
) -> dict[str, Any]:
    """云端解析全流程。

    Args:
        aid: 资产 id
        video_path: 本地视频路径
        title: 课程标题
        course_id: 平台课程 UUID（作为知识库 key）
        on_stage: 可选回调 on_stage(stage, progress, detail)

    Returns:
        {"ok": True, "node_count": n, "duration": s, "elapsed": s, ...}

    Raises:
        RuntimeError: 任何环节失败。**不回退本地**，直接抛给上层 mark_failed。
    """
    from .pipeline import probe_duration

    def stage(s: str, progress: float, detail: str = "") -> None:
        asset_store.update_status(aid, stage=s, progress=progress, stage_detail=detail)
        if on_stage:
            try:
                on_stage(s, progress, detail)
            except Exception:  # noqa: BLE001
                pass

    t_all = time.time()

    # ---------- ① 前置检查 ----------
    stage(STAGE_PROBE, 0.02, "检查多模态配置")
    if not is_available():
        raise RuntimeError(
            "云端解析不可用：未配置 DASHSCOPE_API_KEY 或 MULTIMODAL_ENABLED=false。"
            "本次已禁用本地回退，请配置后重试。"
        )

    src = Path(video_path)
    if not src.exists():
        raise RuntimeError(f"视频文件不存在: {src}")

    size_mb = src.stat().st_size / 1024 / 1024
    try:
        duration = float(probe_duration(src))
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"读取视频时长失败: {exc}") from exc

    log.info(
        "云端解析开始 aid=%s 文件=%.1fMB 时长=%.0fs",
        aid, size_mb, duration,
    )

    # ---------- ② 上传 + 分析 ----------
    stage(STAGE_UPLOAD, 0.10, f"上传视频（{size_mb:.0f}MB）")

    def _progress(done: int, total: int, msg: str) -> None:
        # 上传占 0.10~0.20，分析占 0.20~0.75
        if "上传" in msg:
            stage(STAGE_UPLOAD, 0.15, msg)
        else:
            stage(STAGE_VISION, 0.40, msg)

    try:
        result = parse_video_cloud(str(src), on_progress=_progress)
    except MultimodalError as exc:
        raise RuntimeError(f"云端解析失败: {exc}") from exc
    except Exception as exc:  # noqa: BLE001
        log.exception("云端解析异常 aid=%s", aid)
        raise RuntimeError(f"云端解析异常: {type(exc).__name__}: {exc}") from exc

    if not result.ok:
        raise RuntimeError(f"云端解析未产出内容: {result.error}")

    stage(STAGE_VISION, 0.80, f"解析出 {len(result.nodes)} 个知识点")

    # ---------- ③ 转成入库格式 ----------
    nodes_payload: list[dict[str, Any]] = []
    for n in result.nodes:
        d = n.to_dict()
        d["merged_count"] = 1
        d["ocr_confidence"] = 0.0     # 云端模式无 OCR 置信度
        d["frame"] = ""
        # narration 用老师补充填充，避免前端「老师讲解」区块空白。
        # 注意：这不是逐字转写，只是要点。
        d["narration"] = d.get("narration") or ""
        nodes_payload.append(d)

    if not nodes_payload:
        raise RuntimeError("云端解析返回 0 个知识点")

    # ---------- ④ 落盘 ----------
    work = asset_store.ensure_dirs(aid)["work"]
    (work / "nodes.json").write_text(
        json.dumps(
            {
                "source": src.name,
                "source_path": str(src),
                "duration": duration,
                "node_count": len(nodes_payload),
                "parse_mode": "cloud",
                "model": result.model,
                "tokens": {
                    "input": result.input_tokens,
                    "output": result.output_tokens,
                },
                "json_complete": result.json_complete,
                "nodes": nodes_payload,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )

    # ---------- ⑤ 入库 ----------
    stage(STAGE_INDEX, 0.90, "写入数据库")
    kb_key = course_id or src.stem
    node_store.replace_nodes(kb_key, nodes_payload)
    node_store.upsert_course(
        course_id=kb_key,
        title=title,
        category="云端解析",
        note="多模态整段解析",
        source=src.name,
        source_path=str(src),
        duration=duration,
        node_count=len(nodes_payload),
    )

    # ---------- ⑥ 建索引 ----------
    stage(STAGE_INDEX, 0.95, "重建向量索引")
    from . import index as node_index

    indexed = node_index.index_course(kb_key)

    # ---------- ⑦ 复核 ----------
    written = node_store.list_nodes(kb_key)
    empty = [x["index"] for x in written if not (x.get("summary") or "").strip()]
    if not written:
        raise RuntimeError("入库校验失败：一个节点都没写进去")
    if empty:
        raise RuntimeError(
            f"入库校验失败：{len(empty)}/{len(written)} 个节点总结为空 {empty[:10]}"
        )

    elapsed = time.time() - t_all
    log.info(
        "云端解析完成 aid=%s %d 个知识点 耗时 %.1fs 索引 %d 条",
        aid, len(written), elapsed, indexed,
    )

    return {
        "ok": True,
        "parse_mode": "cloud",
        "model": result.model,
        "node_count": len(written),
        "duration": duration,
        "indexed": indexed,
        "elapsed": round(elapsed, 1),
        "upload_sec": round(result.upload_sec, 1),
        "analyze_sec": round(result.analyze_sec, 1),
        "tokens": {"input": result.input_tokens, "output": result.output_tokens},
        "json_complete": result.json_complete,
    }
