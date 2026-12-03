"""视频资产：上传、状态机、维护。

这是「个人上传视频」的维护层，与「知识点解析」解耦：
  - 资产负责：文件在哪、归谁、解析到哪一步、失败原因
  - 解析负责：怎么切知识点（pipeline.py，依赖 content_kind）

状态机：
    UPLOADED → ANALYZING → READY / FAILED
                  │
                  ├─ PROBE     探测时长/编码
                  ├─ CLASSIFY  判定内容形态
                  ├─ SPLIT     切知识点
                  ├─ OCR / ASR
                  ├─ LLM       结构化
                  └─ INDEX     入向量库
"""
from __future__ import annotations

import hashlib
import json
import shutil
import time
import uuid
from pathlib import Path
from typing import Any

from ..config import DATA_DIR
from ..memory.store import get_conn

# 上传文件与解析产物存放位置
UPLOAD_DIR = DATA_DIR / "uploads"
ASSET_DIR = DATA_DIR / "assets"

# 状态常量
STATUS_UPLOADED = "UPLOADED"
STATUS_ANALYZING = "ANALYZING"
STATUS_READY = "READY"
STATUS_FAILED = "FAILED"

STAGE_LABELS = {
    "PROBE": "探测视频信息",
    "CLASSIFY": "判定内容形态",
    "SPLIT": "切分知识点",
    "OCR": "识别画面文字",
    "ASR": "转写语音",
    "LLM": "生成总结",
    "INDEX": "建立索引",
}

# 允许的扩展名
ALLOWED_EXT = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".flv", ".m4v"}
# 单文件大小上限（演示环境保守一点）
MAX_SIZE_BYTES = 500 * 1024 * 1024


def asset_id() -> str:
    return uuid.uuid4().hex[:12]


def asset_dirs(aid: str) -> dict[str, Path]:
    return {
        "upload": UPLOAD_DIR / aid,
        "work": ASSET_DIR / aid,
    }


def ensure_dirs(aid: str) -> dict[str, Path]:
    dirs = asset_dirs(aid)
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)
    return dirs


# ---------------------------------------------------------------- 创建 / 查询


def create_asset(
    original_path: str,
    title: str,
    owner_user_id: str = "local",
    course_id: str | None = None,
    slug: str | None = None,
    source_type: str = "UPLOAD",
    size_bytes: int = 0,
    duration: float = 0.0,
    file_hash: str = "",
    aid: str | None = None,
) -> dict[str, Any]:
    """创建资产记录。

    Args:
        aid: 指定资产 id。**上传接口必须传**——因为它已经用这个 id
             建好了上传目录（``UPLOAD_DIR / aid``）。不传则内部新生成，
             会导致数据库 id 与磁盘目录名不一致，后续 ``GET /assets/{id}``
             全部 404（2026-12-03 修复的真实 bug）。
    """
    if not aid:
        aid = asset_id()
    now = time.time()
    conn = get_conn()
    conn.execute(
        """
        INSERT INTO video_assets(id, owner_user_id, course_id, title, slug, source_type,
                                 original_path, duration, size_bytes, file_hash,
                                 status, progress, created_at, updated_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            aid,
            owner_user_id,
            course_id,
            title,
            slug,
            source_type,
            original_path,
            duration,
            size_bytes,
            file_hash,
            STATUS_UPLOADED,
            0.0,
            now,
            now,
        ),
    )
    conn.commit()
    return get_asset(aid) or {}


def get_asset(aid: str, owner_user_id: str | None = None) -> dict[str, Any] | None:
    if owner_user_id is None:
        row = get_conn().execute("SELECT * FROM video_assets WHERE id=?", (aid,)).fetchone()
    else:
        row = get_conn().execute(
            "SELECT * FROM video_assets WHERE id=? AND owner_user_id=?", (aid, owner_user_id)
        ).fetchone()
    return dict(row) if row else None


def list_assets(
    owner_user_id: str | None = None,
    status: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """列出资产。

    后台管理场景**不按用户过滤**（owner_user_id 传 None 即全站可见）。
    这个参数只用于「按上传人筛选」的可选场景，默认不过滤。
    """
    sql = "SELECT * FROM video_assets WHERE 1=1"
    params: list[Any] = []
    if owner_user_id:
        sql += " AND owner_user_id=?"
        params.append(owner_user_id)
    if status:
        sql += " AND status=?"
        params.append(status)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    rows = get_conn().execute(sql, params).fetchall()
    return [_decorate(dict(r)) for r in rows]


def _decorate(asset: dict[str, Any]) -> dict[str, Any]:
    """补充前端需要的派生字段（含预估剩余时间）。"""
    asset["stage_label"] = STAGE_LABELS.get(asset.get("stage") or "", "")
    asset["status_label"] = {
        STATUS_UPLOADED: "待解析",
        STATUS_ANALYZING: "解析中",
        STATUS_READY: "已完成",
        STATUS_FAILED: "解析失败",
    }.get(asset.get("status") or "", asset.get("status") or "")

    # 预估剩余时间：按「已耗时 / 已进度」线性外推
    # 只在解析中、进度在 (5%, 99%) 之间才有意义
    asset["eta_seconds"] = None
    if asset.get("status") == STATUS_ANALYZING:
        progress = float(asset.get("progress") or 0)
        started = float(asset.get("started_at") or 0)
        if started > 0 and 0.05 < progress < 0.99:
            elapsed = time.time() - started
            total_est = elapsed / progress
            asset["eta_seconds"] = max(0, int(total_est - elapsed))
    return asset


# ---------------------------------------------------------------- 状态更新


def update_status(
    aid: str,
    status: str | None = None,
    stage: str | None = None,
    progress: float | None = None,
    error_message: str | None = None,
    node_count: int | None = None,
    duration: float | None = None,
    content_kind: str | None = None,
    kind_confidence: float | None = None,
    kind_reason: str | None = None,
    course_id: str | None = None,
    slug: str | None = None,
    original_path: str | None = None,
    stage_detail: str | None = None,
    started_at: float | None = None,
) -> None:
    """更新资产状态（只更新传入的字段）。"""
    sets: list[str] = []
    params: list[Any] = []

    mapping = {
        "status": status,
        "stage": stage,
        "progress": progress,
        "error_message": error_message,
        "node_count": node_count,
        "duration": duration,
        "content_kind": content_kind,
        "kind_confidence": kind_confidence,
        "kind_reason": kind_reason,
        "course_id": course_id,
        "slug": slug,
        "original_path": original_path,
        "stage_detail": stage_detail,
        "started_at": started_at,
    }
    # stage_detail 从 mapping 里剔除，后面单独处理（None = 清空，而不是忽略）
    for col, val in mapping.items():
        if val is not None and col != "stage_detail":
            sets.append(f"{col}=?")
            params.append(val)
    # stage_detail 例外：传 None 表示「清空」。
    # 上一阶段的提示不能残留到下一阶段，否则前端会一直显示
    # 「转写第 7/7 段」这种过期文案（实测踩过：切分阶段还显示转写进度）。
    sets.append("stage_detail=?")
    params.append(stage_detail if stage_detail is not None else "")

    if not sets:
        return
    sets.append("updated_at=?")
    params.append(time.time())
    params.append(aid)

    conn = get_conn()
    conn.execute(f"UPDATE video_assets SET {', '.join(sets)} WHERE id=?", params)
    conn.commit()


def mark_failed(aid: str, message: str, stage: str | None = None) -> None:
    update_status(
        aid,
        status=STATUS_FAILED,
        stage=stage,
        error_message=message[:500],
        progress=0.0,
    )


# ---------------------------------------------------------------- 文件操作


def file_hash(path: str | Path) -> str:
    """计算文件 hash（用于秒传/去重）。分块读，避免大文件占内存。"""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def find_by_hash(hash_value: str, owner_user_id: str | None = None) -> dict[str, Any] | None:
    """相同 hash 的已完成资产（**全局去重**，不限上传人）。

    后台管理场景：同一个视频文件被不同人多传一次很常见，
    复用已有解析结果能省掉一次 9 分钟的管线。
    """
    if owner_user_id:
        row = get_conn().execute(
            """
            SELECT * FROM video_assets
            WHERE file_hash=? AND owner_user_id=? AND status=?
            ORDER BY created_at DESC LIMIT 1
            """,
            (hash_value, owner_user_id, STATUS_READY),
        ).fetchone()
    else:
        row = get_conn().execute(
            """
            SELECT * FROM video_assets
            WHERE file_hash=? AND status=?
            ORDER BY created_at DESC LIMIT 1
            """,
            (hash_value, STATUS_READY),
        ).fetchone()
    return dict(row) if row else None


def save_upload(aid: str, src: Path, filename: str) -> Path:
    """把上传的临时文件搬到资产目录。"""
    dirs = ensure_dirs(aid)
    ext = Path(filename).suffix.lower()
    target = dirs["upload"] / f"original{ext}"
    shutil.move(str(src), str(target))
    return target


def delete_asset(aid: str, owner_user_id: str = "local") -> bool:
    """删除资产（记录 + 文件 + 产物）。"""
    asset = get_asset(aid, owner_user_id)
    if asset is None:
        return False

    conn = get_conn()
    conn.execute("DELETE FROM video_assets WHERE id=?", (aid,))
    conn.commit()

    # 清理磁盘（失败不影响记录删除）
    for d in asset_dirs(aid).values():
        shutil.rmtree(d, ignore_errors=True)

    # 清理知识点与索引
    try:
        from . import index as node_index
        from . import store as node_store

        if asset.get("slug"):
            node_store.delete_course(asset["slug"])
            node_index.build_vectorstore().delete(where={"course_id": asset["slug"]})
    except Exception:  # noqa: BLE001
        pass

    return True


def stats(owner_user_id: str | None = None) -> dict[str, Any]:
    """资产统计。后台管理场景传 None 即全站统计。"""
    conn = get_conn()
    if owner_user_id:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS c FROM video_assets WHERE owner_user_id=? GROUP BY status",
            (owner_user_id,),
        ).fetchall()
        total = conn.execute(
            "SELECT COUNT(*) AS c FROM video_assets WHERE owner_user_id=?", (owner_user_id,)
        ).fetchone()["c"]
    else:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS c FROM video_assets GROUP BY status"
        ).fetchall()
        total = conn.execute("SELECT COUNT(*) AS c FROM video_assets").fetchone()["c"]
    return {
        "total": int(total or 0),
        "by_status": {r["status"]: int(r["c"]) for r in rows},
    }
