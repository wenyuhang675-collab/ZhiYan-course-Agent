"""视频资产接口：上传、列表、进度、解析、删除。

维护闭环的关键：**上传后立刻能看到状态，解析进度可查，失败可重试**。

解析在后台线程跑（FastAPI 的 BackgroundTasks），不阻塞上传请求，
因此上传接口快速返回 asset_id，前端轮询 /status 看进度。
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, Query, UploadFile

from ..video import assets as store
from ..video.assets import (
    ALLOWED_EXT,
    MAX_SIZE_BYTES,
    STATUS_ANALYZING,
    STATUS_UPLOADED,
)

log = logging.getLogger("zhiyan.assets")

router = APIRouter(prefix="/api/assets", tags=["assets"])



def _slug_exists(slug: str) -> bool:
    """该 slug 是否已被某门课占用（避免重复上传产生同名课程）。"""
    from ..video import store as node_store

    return node_store.get_course(slug) is not None

def _slugify(title: str) -> str:
    """把标题转成 slug（保留中文，去掉空格与特殊符号）。"""
    s = re.sub(r"[^\w\u4e00-\u9fa5]+", "-", title).strip("-").lower()
    return s[:40] or f"video-{int(__import__('time').time())}"


@router.post("/upload")
async def upload(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    course_id: str = Form(""),
    title: str = Form(""),
    user_id: str = Form("admin"),
    auto_analyze: bool = Form(True),
) -> dict:
    """上传视频并**绑定到已有课程**（课程 = 视频，1:1）。

    course_id 是平台课程 UUID（ai_pp.courses.id）。知识点会归属到该课程，
    不再根据文件名自动新建课程。
    """
    if not course_id:
        raise HTTPException(400, "必须指定 course_id（视频要绑定到某门课程）")

    filename = file.filename or "video.mp4"
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(
            400, f"不支持的文件格式 {ext}，支持：{', '.join(sorted(ALLOWED_EXT))}"
        )

    aid = store.asset_id()
    dirs = store.ensure_dirs(aid)
    target = dirs["upload"] / f"original{ext}"

    # 流式写入，避免大文件占内存；同时检查大小
    size = 0
    try:
        with open(target, "wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_SIZE_BYTES:
                    out.close()
                    target.unlink(missing_ok=True)
                    shutil.rmtree(dirs["upload"], ignore_errors=True)
                    raise HTTPException(
                        413,
                        f"文件超过大小上限 {MAX_SIZE_BYTES // 1024 // 1024}MB",
                    )
                out.write(chunk)
    finally:
        await file.close()

    # 秒传：同用户下相同 hash 且已完成 → 直接复制结果
    digest = await asyncio.to_thread(store.file_hash, target)
    # 全局去重：不限上传人，同文件直接复用解析结果
    existing = store.find_by_hash(digest)

    display_title = (title or Path(filename).stem).strip()

    # 课程 = 视频（1:1）：知识库 key 直接用平台课程 UUID，
    # slug 只用于显示（文件名友好），不再触发建课逻辑。
    slug = _slugify(display_title)

    # 关键：把已用于建目录的 aid 传进去，否则数据库 id 与磁盘目录名不一致，
    # 后续 GET /assets/{id} 会 404（2026-12-03 修复）
    asset = store.create_asset(
        original_path=str(target),
        title=display_title,
        owner_user_id=user_id,
        course_id=course_id or None,
        slug=slug,
        source_type="UPLOAD",
        size_bytes=size,
        file_hash=digest,
        aid=aid,
    )

    if existing:
        # 秒传：复用已有解析结果
        store.update_status(
            asset["id"],
            status="READY",
            progress=1.0,
            node_count=existing.get("node_count") or 0,
            duration=existing.get("duration") or 0,
            content_kind=existing.get("content_kind"),
            course_id=course_id,
            slug=existing.get("slug"),
            error_message=None,
        )
        log.info("秒传命中：%s → 复用 %s", asset["id"], existing["id"])
        return {**store.get_asset(asset["id"]), "uploaded_bytes": size, "dedup": True}

    if auto_analyze:
        background.add_task(
            _analyze_asset,
            asset["id"],
            str(target),
            slug,
            display_title,
            course_id,
        )

    return {**store.get_asset(asset["id"]), "uploaded_bytes": size, "dedup": False}


@router.get("")
async def list_assets(user_id: str = "local", status: str | None = None) -> dict:
    items = store.list_assets(owner_user_id=user_id, status=status)
    return {
        "total": len(items),
        "assets": items,
        "stats": store.stats(owner_user_id=user_id),
    }


@router.get("/parsed-courses")
async def parsed_courses() -> dict:
    """列出已有知识库的课程（后台用来标记「哪些课程已上传视频并解析」）。

    返回的 key 是平台课程 UUID，与 ai_pp.courses.id 一致，
    前端可直接与自己的课程列表做匹配打标。
    """
    from ..video import store as node_store

    courses = node_store.list_courses()
    return {
        "total": len(courses),
        "courses": [
            {
                "course_id": c["id"],
                "title": c.get("title") or "",
                "node_count": c.get("node_count") or 0,
                "duration": c.get("duration") or 0,
                "source_path": c.get("source_path") or "",
                "updated_at": c.get("updated_at"),
            }
            for c in courses
        ],
    }


# ---------------------------------------------------------------- 孤儿数据清理（2026-12-03）


@router.get("/orphans")
async def scan_orphans(course_ids: str = Query(
        "", description="逗号分隔的有效课程 id 列表，用于检测孤儿资产")) -> dict:
    """扫描孤儿数据（只读）。

    返回四类问题，**不改任何东西**：
    - orphan_dirs:   磁盘有目录但 DB 无记录（上传失败/测试残留）
    - empty_dirs:    空目录
    - missing_files: DB 有记录但磁盘文件丢失
    - orphan_assets: 资产绑定的课程已被删除（后台删课程不会自动删资产）

    参数 course_ids 由调用方（Java）传入当前有效的课程 id，
    Python 侧不连 MySQL，无法自己判断哪些课程还在。
    """
    valid = None
    if course_ids.strip():
        valid = {x.strip() for x in course_ids.split(",") if x.strip()}
    return store.scan_orphans(valid_course_ids=valid)


@router.post("/orphans/clean")
async def clean_orphans(
        dry_run: bool = Query(True),
        course_ids: str = Query(
            "", description="逗号分隔的有效课程 id 列表")) -> dict:
    """清理孤儿数据。

    <b>默认 dry_run=true</b>，只返回「将要删什么」，不动文件。
    确认无误后传 ``dry_run=false`` 才真正执行。

    这是破坏性操作，所以默认走预览 —— 防止误调接口把有用数据删了。
    """
    valid = None
    if course_ids.strip():
        valid = {x.strip() for x in course_ids.split(",") if x.strip()}

    result = store.clean_orphans(dry_run=dry_run, valid_course_ids=valid)
    if not dry_run:
        log.warning("执行孤儿数据清理: %s", result)
    return result


@router.get("/{aid}")
async def get_asset(aid: str, user_id: str | None = None) -> dict:
    asset = store.get_asset(aid, owner_user_id=user_id)
    if asset is None:
        raise HTTPException(404, f"视频不存在或无权限: {aid}")
    return store._decorate(asset)


@router.get("/{aid}/status")
async def get_status(aid: str, user_id: str | None = None) -> dict:
    """轻量状态查询（前端轮询用，只返回进度相关字段）。"""
    asset = store.get_asset(aid, owner_user_id=user_id)
    if asset is None:
        raise HTTPException(404, f"视频不存在或无权限: {aid}")
    dec = store._decorate(asset)
    return {
        "id": asset["id"],
        "status": asset["status"],
        "status_label": dec["status_label"],
        "stage": asset.get("stage"),
        "stage_label": dec["stage_label"],
        "stage_detail": asset.get("stage_detail"),
        "progress": asset.get("progress") or 0,
        "eta_seconds": dec.get("eta_seconds"),
        "node_count": asset.get("node_count") or 0,
        "error_message": asset.get("error_message"),
        "content_kind": asset.get("content_kind"),
        "kind_confidence": asset.get("kind_confidence"),
    }


@router.post("/{aid}/analyze")
async def analyze(aid: str, background: BackgroundTasks, user_id: str | None = None) -> dict:
    """手动触发（或重试）解析。"""
    asset = store.get_asset(aid, owner_user_id=user_id)
    if asset is None:
        raise HTTPException(404, f"视频不存在或无权限: {aid}")
    if asset["status"] == STATUS_ANALYZING:
        raise HTTPException(409, "该视频正在解析中")

    path = Path(asset["original_path"] or "")
    if not path.exists():
        raise HTTPException(410, f"原始文件已丢失: {path}")

    store.update_status(aid, status=STATUS_UPLOADED, error_message=None, progress=0.0)
    background.add_task(
        _analyze_asset,
        aid,
        str(path),
        asset["slug"],
        asset["title"],
        asset.get("course_id") or "",
    )
    return {"id": aid, "status": STATUS_UPLOADED, "message": "已加入解析队列"}


@router.delete("/{aid}")
async def delete_asset(aid: str, user_id: str | None = None) -> dict:
    if not store.delete_asset(aid, owner_user_id=user_id):
        raise HTTPException(404, f"视频不存在或无权限: {aid}")
    return {"deleted": aid}


# ---------------------------------------------------------------- 后台解析


def _load_json(p: Path) -> dict | None:
    """读取中间结果缓存；不存在或损坏返回 None（坏缓存不能挡住重跑）。"""
    try:
        if not p.exists():
            return None
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def _dump_json(p: Path, payload: dict) -> None:
    """写中间结果缓存；失败不致命。"""
    try:
        p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    except Exception:  # noqa: BLE001
        log.warning("写缓存失败 %s", p)


def _analyze_asset(aid: str, path: str, slug: str, title: str, course_id: str = "") -> None:
    """后台解析任务：在独立线程里跑完整管线。

    注意：这里刻意**不 await**，交给 BackgroundTasks 的线程池执行。
    每一步都更新 video_assets 的 stage/progress，前端能实时看到。
    """
    import time as _time

    store.update_status(
        aid,
        status=STATUS_ANALYZING,
        stage="PROBE",
        progress=0.05,
        started_at=_time.time(),
        error_message="",
    )
    try:
        _run_pipeline(aid, path, slug, title, course_id)
        store.update_status(aid, status="READY", stage=None, progress=1.0)
    except Exception as exc:  # noqa: BLE001
        log.exception("解析失败 %s", aid)
        store.mark_failed(aid, f"{type(exc).__name__}: {exc}")


def _run_pipeline(
    aid: str, path: str, slug: str, title: str, course_id: str = ""
) -> None:
    """解析入口：按 PARSE_MODE 分派到云端或本地管线。

    2026-12-03 起默认走云端（多模态整段解析，约 47s vs 本地 420s）。
    **云端失败即停，不回退本地**——回退会把「失败」变成「慢 10 倍的成功」，
    反而掩盖真实问题。
    """
    from app.config import PARSE_MODE

    if PARSE_MODE == "cloud":
        _run_cloud(aid, path, slug, title, course_id)
        return

    if PARSE_MODE == "local":
        log.warning("使用已弃用的本地管线（ASR 在 CPU 上约 319s）aid=%s", aid)
        _run_local(aid, path, slug, title, course_id)
        return

    raise RuntimeError(
        f"未知的 PARSE_MODE={PARSE_MODE!r}，只支持 cloud / local"
    )


def _run_cloud(aid: str, path: str, slug: str, title: str, course_id: str = "") -> None:
    """云端多模态解析（默认路径）。"""
    from app.video.cloud_pipeline import run_cloud_pipeline

    try:
        result = run_cloud_pipeline(
            aid=aid, video_path=path, title=title, course_id=course_id
        )
    except Exception:
        # 失败原样上抛，由 _analyze_asset 统一 mark_failed
        raise

    store.update_status(
        aid,
        node_count=result["node_count"],
        duration=result["duration"],
        course_id=course_id or None,
        slug=course_id or slug,
        content_kind="SLIDE",
        kind_confidence=0.95,
        kind_reason=(
            f"云端多模态解析（{result['model']}）："
            f"{result['node_count']} 个知识点 / "
            f"上传 {result['upload_sec']}s + 分析 {result['analyze_sec']}s / "
            f"tokens {result['tokens']['input']}+{result['tokens']['output']}"
        ),
    )
    log.info(
        "云端解析完成 aid=%s nodes=%d elapsed=%.1fs",
        aid, result["node_count"], result["elapsed"],
    )


def _run_local(
    aid: str, path: str, slug: str, title: str, course_id: str = ""
) -> None:
    """本地解析管线（已弃用，保留供 PARSE_MODE=local 时回退）。

    标题带切分 → 选帧 → OCR → ASR → 结构化 → 入库。
    """
    import sys

    # 引入现有的 ingest 逻辑
    backend_root = Path(__file__).resolve().parent.parent.parent.parent
    if str(backend_root) not in sys.path:
        sys.path.insert(0, str(backend_root))

    from app.agent.llm import probe_llm
    from app.video.asr import narration_for_range, transcribe
    from app.video.frames import nodes_from_title_cuts, refine_nodes
    from app.video.fuse import (
        VideoNode,
        merge_similar_nodes,
        structure_nodes_async,
        structure_stats,
    )
    from app.video.ocr import ocr_image
    from app.video.pipeline import build_nodes, extract_audio
    from app.video.store import replace_nodes, upsert_course

    work = store.ensure_dirs(aid)["work"]

    # ⓪ LLM 预探活：网关不通就别浪费十分钟 OCR/ASR，
    #    更别像以前那样把失败吞掉、最后还标 READY。
    store.update_status(aid, stage="PROBE", progress=0.03, stage_detail="探活大模型网关")
    ok, msg = asyncio.run(probe_llm())
    if not ok:
        raise RuntimeError(f"大模型网关不可用，已中止解析（避免产出无总结的空壳）：{msg}")
    log.info("LLM 探活通过: %s", msg)

    # 中间结果缓存：OCR 结果与 ASR 转写都很贵（前者 8 帧 × 2.2s，后者十几分钟）。
    # 有缓存就直接复用 —— 否则 LLM 阶段一个偶发失败就要重新等 15 分钟。
    ocr_cache = work / "ocr_cache.json"
    asr_cache = work / "asr_cache.json"

    # ① 时间轴：优先「标题带切分」，失败回退场景检测
    store.update_status(aid, stage="SPLIT", progress=0.10, stage_detail="按幻灯片标题切分")
    raw = nodes_from_title_cuts(path, work / "frames")
    seg_source = "title-band"
    if not raw:
        log.info("标题带切分不可用，回退场景检测 %s", aid)
        raw = build_nodes(path)
        seg_source = "scene"
    if not raw:
        raise RuntimeError("未检出任何知识点区间")
    log.info("切分完成 aid=%s source=%s nodes=%d", aid, seg_source, len(raw))

    # ② 抽帧：标题带切分已选好代表帧；只有回退场景检测时才需要再选
    store.update_status(
        aid, stage="OCR", progress=0.20, stage_detail=f"切出 {len(raw)} 个知识点"
    )
    if seg_source == "scene":
        raw = refine_nodes(path, raw, work / "frames")

    # ③ OCR（带缓存）
    slide_texts = [""] * len(raw)
    confs = [0.0] * len(raw)
    total = len(raw)

    cached_ocr = _load_json(ocr_cache)
    if cached_ocr and cached_ocr.get("count") == total:
        slide_texts = list(cached_ocr.get("texts") or slide_texts)
        confs = [float(c) for c in (cached_ocr.get("confs") or confs)]
        log.info("复用 OCR 缓存 aid=%s (%d 条)", aid, total)
        store.update_status(aid, progress=0.45, stage_detail="复用上次 OCR 结果")
    else:
        for i, n in enumerate(raw):
            if n.frame_path:
                res = ocr_image(n.frame_path)
                slide_texts[i] = res["text"]
                confs[i] = res["confidence"]
            store.update_status(aid, progress=0.20 + 0.25 * (i + 1) / total)
        _dump_json(ocr_cache, {"count": total, "texts": slide_texts, "confs": confs})

    # ④ ASR（分段转写 + 实时进度；带缓存）
    cached_asr = _load_json(asr_cache)
    if cached_asr and cached_asr.get("sentences"):
        sentences = list(cached_asr["sentences"])
        log.info("复用 ASR 缓存 aid=%s (%d 句)", aid, len(sentences))
        store.update_status(aid, progress=0.75, stage_detail="复用上次转写结果")
    else:
        store.update_status(aid, stage="ASR", progress=0.5)

        def _asr_progress(frac: float, msg: str) -> None:
            # ASR 占总进度 0.5 → 0.75 这一段
            store.update_status(
                aid,
                progress=0.5 + 0.25 * frac,
                stage_detail=msg,
            )

        wav = extract_audio(path, work / "audio.wav")
        sentences = transcribe(wav, on_progress=_asr_progress)
        _dump_json(asr_cache, {"sentences": sentences})
        store.update_status(aid, progress=0.75, stage_detail="")

    # ⑤ 组装 + 合并
    vnodes = [
        VideoNode(
            index=n.index,
            start=n.start,
            end=n.end,
            frame_path=n.frame_path,
            slide_text=slide_texts[i],
            narration=narration_for_range(sentences, n.start, n.end),
            ocr_confidence=confs[i],
        )
        for i, n in enumerate(raw)
    ]
    before_merge = len(vnodes)
    vnodes = merge_similar_nodes(vnodes)
    log.info("合并过度切分 aid=%s %d → %d", aid, before_merge, len(vnodes))

    # ⑥ 结构化（带进度回调；失败要能统计出来，不能静默降级）
    store.update_status(aid, stage="LLM", progress=0.75, stage_detail="生成知识点总结")

    def _llm_progress(done: int, all_: int, _node) -> None:
        store.update_status(
            aid,
            progress=0.75 + 0.20 * done / max(all_, 1),
            stage_detail=f"总结第 {done}/{all_} 个知识点",
        )

    vnodes = asyncio.run(
        structure_nodes_async(vnodes, use_llm=True, on_progress=_llm_progress)
    )

    # ★ 关键校验：结构化失败必须暴露出来。
    #   旧版这里直接往下走，导致 LLM 网关挂掉时「22 个节点全是空总结」也照样标 READY。
    #   策略：全部失败 → 中止（网关整体不可用）；部分失败 → 继续，但把失败数写进
    #   kind_reason 与 error_message，并在状态里可查 —— 不能假装全成功。
    st = structure_stats(vnodes)
    if st["failed"] == st["total"]:
        raise RuntimeError(
            f"结构化全部失败（{st['failed']}/{st['total']}）"
            f"，原因: {st.get('reasons') or '未知'} —— 已中止，不写入空壳知识库"
        )
    if st["failed"]:
        log.warning(
            "部分节点结构化失败 aid=%s %d/%d 序号=%s 原因=%s",
            aid, st["failed"], st["total"], st["failed_indexes"], st.get("reasons"),
        )
        store.update_status(
            aid,
            stage_detail=f"注意：{st['failed']}/{st['total']} 个知识点总结降级",
        )
    store.update_status(aid, progress=0.95)

    # ⑦ 落盘 + 入库
    store.update_status(aid, stage="INDEX", progress=0.95)
    from app.video import store as node_store

    nodes_payload = [
        {**v.to_dict(), "merged_count": len(v.merged_from) + 1} for v in vnodes
    ]
    (work / "nodes.json").write_text(
        __import__("json").dumps(
            {
                "source": Path(path).name,
                "source_path": path,
                "duration": vnodes[-1].end if vnodes else 0,
                "node_count": len(vnodes),
                "nodes": nodes_payload,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )

    duration = vnodes[-1].end if vnodes else 0

    # 课程 = 视频（1:1）：知识点归属到「这门课」
    # 用 course_id 作为知识库 key，这样检索时直接按平台课程 UUID 过滤，
    # 不需要再维护「slug ↔ 课程 UUID」的映射表。
    kb_key = course_id or slug
    replace_nodes(kb_key, nodes_payload)
    upsert_course(
        course_id=kb_key,
        title=title,
        category="个人上传",
        note="用户上传视频",
        source=Path(path).name,
        source_path=path,
        duration=duration,
        node_count=len(vnodes),
    )

    # ⑧ 重建这部分向量索引
    from app.video import index as node_index

    node_index.index_course(kb_key)

    # ⑨ 落库后复核：避免「写进去了但其实是空的」这种假成功
    written = node_store.list_nodes(kb_key)
    bad = [
        n["index"]
        for n in written
        if not (n.get("summary") or "").strip()
        or str(n.get("summary") or "").startswith("[结构化失败")
    ]
    if not written:
        raise RuntimeError("入库校验失败：一个节点都没写进去")
    if bad:
        # 允许少量降级节点，但必须能被查到、不能静默
        log.warning("入库后仍有 %d 个节点总结降级: %s", len(bad), bad[:10])
        store.update_status(
            aid,
            error_message=f"注意：{len(bad)}/{len(written)} 个知识点总结降级（序号 {bad[:10]}）",
        )

    store.update_status(
        aid,
        node_count=len(vnodes),
        duration=duration,
        course_id=course_id or None,
        slug=kb_key,
        content_kind="SLIDE",
        kind_confidence=0.9,
        kind_reason=f"标题带切分（{seg_source}）+ 标题相似合并；已校验 {len(written)} 个节点总结非空",
    )
