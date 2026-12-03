"""知识点（video_nodes）的数据访问层。

表结构在 memory/store.py 的 SCHEMA 里定义，这里只做读写。
节点 ID 用 `{course_id}:{node_index}` 复合形式，全局唯一且自带归属信息。
"""
from __future__ import annotations

import json
import time
from typing import Any

from ..memory.store import get_conn


def node_id(course_id: str, node_index: int) -> str:
    return f"{course_id}:{node_index}"


# ---------------------------------------------------------------- 课程


def upsert_course(
    course_id: str,
    title: str,
    category: str = "",
    note: str = "",
    source: str = "",
    source_path: str = "",
    duration: float = 0.0,
    node_count: int = 0,
) -> None:
    now = time.time()
    conn = get_conn()
    conn.execute(
        """
        INSERT INTO video_courses(id, title, category, note, source, source_path,
                                  duration, node_count, created_at, updated_at)
        VALUES(?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET
            title=excluded.title, category=excluded.category, note=excluded.note,
            source=excluded.source, source_path=excluded.source_path,
            duration=excluded.duration, node_count=excluded.node_count,
            updated_at=excluded.updated_at
        """,
        (course_id, title, category, note, source, source_path, duration, node_count, now, now),
    )
    conn.commit()


def list_courses() -> list[dict[str, Any]]:
    rows = get_conn().execute(
        "SELECT * FROM video_courses ORDER BY created_at ASC"
    ).fetchall()
    return [dict(r) for r in rows]


def get_course(course_id: str) -> dict[str, Any] | None:
    row = get_conn().execute(
        "SELECT * FROM video_courses WHERE id=?", (course_id,)
    ).fetchone()
    return dict(row) if row else None


def delete_course(course_id: str) -> None:
    conn = get_conn()
    conn.execute("DELETE FROM video_nodes WHERE course_id=?", (course_id,))
    conn.execute("DELETE FROM video_courses WHERE id=?", (course_id,))
    conn.commit()


# ---------------------------------------------------------------- 节点


def _to_row(course_id: str, node: dict[str, Any]) -> tuple:
    idx = int(node["index"])
    return (
        node_id(course_id, idx),
        course_id,
        idx,
        float(node["start"]),
        float(node["end"]),
        str(node.get("title") or ""),
        str(node.get("summary") or ""),
        json.dumps(node.get("key_points") or [], ensure_ascii=False),
        json.dumps(node.get("terms") or [], ensure_ascii=False),
        str(node.get("slide_text") or ""),
        str(node.get("narration") or ""),
        json.dumps(node.get("teacher_additions") or [], ensure_ascii=False),
        # ★ 2026-12-03 新增：多模态解析出的图示关系（纯文本）
        str(node.get("visual_relations") or ""),
        float(node.get("ocr_confidence") or 0.0),
        int(node.get("merged_count") or 1),
        str(node.get("frame") or ""),
        time.time(),
    )


def replace_nodes(course_id: str, nodes: list[dict[str, Any]]) -> int:
    """整门课覆盖式写入（先删后插，保证与解析结果一致）。"""
    conn = get_conn()
    conn.execute("DELETE FROM video_nodes WHERE course_id=?", (course_id,))
    conn.executemany(
        """
        INSERT INTO video_nodes(id, course_id, node_index, start_seconds, end_seconds,
                                title, summary, key_points, terms, slide_text, narration,
                                teacher_additions, visual_relations, ocr_confidence,
                                merged_count, frame, created_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        [_to_row(course_id, n) for n in nodes],
    )
    conn.commit()
    return len(nodes)


def _decode(row: Any) -> dict[str, Any]:
    d = dict(row)
    d["key_points"] = json.loads(d.get("key_points") or "[]")
    d["terms"] = json.loads(d.get("terms") or "[]")
    d["teacher_additions"] = json.loads(d.get("teacher_additions") or "[]")
    # 老数据没有这一列（或为 NULL），统一给空串
    d["visual_relations"] = d.get("visual_relations") or ""
    d["start"] = d.pop("start_seconds")
    d["end"] = d.pop("end_seconds")
    d["index"] = d.pop("node_index")
    d["duration"] = round(d["end"] - d["start"], 2)
    return d


def list_nodes(course_id: str) -> list[dict[str, Any]]:
    rows = get_conn().execute(
        "SELECT * FROM video_nodes WHERE course_id=? ORDER BY node_index ASC",
        (course_id,),
    ).fetchall()
    return [_decode(r) for r in rows]


def get_node(course_id: str, node_index: int) -> dict[str, Any] | None:
    row = get_conn().execute(
        "SELECT * FROM video_nodes WHERE course_id=? AND node_index=?",
        (course_id, node_index),
    ).fetchone()
    return _decode(row) if row else None


def node_at(course_id: str, seconds: float) -> dict[str, Any] | None:
    """定位某个时间点落在哪个知识点（进度对齐的核心查询）。"""
    row = get_conn().execute(
        """
        SELECT * FROM video_nodes
        WHERE course_id=? AND start_seconds <= ?
        ORDER BY start_seconds DESC LIMIT 1
        """,
        (course_id, seconds),
    ).fetchone()
    return _decode(row) if row else None


def stats() -> dict[str, Any]:
    conn = get_conn()
    courses = conn.execute("SELECT COUNT(*) AS c FROM video_courses").fetchone()["c"]
    nodes = conn.execute("SELECT COUNT(*) AS c FROM video_nodes").fetchone()["c"]
    total = conn.execute("SELECT SUM(end_seconds - start_seconds) AS s FROM video_nodes").fetchone()["s"]
    return {
        "courses": int(courses or 0),
        "nodes": int(nodes or 0),
        "covered_seconds": round(float(total or 0), 1),
    }

# ---------------------------------------------------------------- 人工校对（2026-12-03）

# 允许人工修改的字段白名单。
# 为什么限制这么严：时间轴(start/end)改了会让播放器跳错位置，
# terms/narration 是从视频提取的，人工改容易失真 —— 这两类要改应该重解析。
EDITABLE_NODE_FIELDS = {"title", "summary", "key_points", "visual_relations"}


def update_node(course_id: str, node_index: int, patch: dict[str, Any]) -> dict[str, Any] | None:
    """人工校对单个知识点。

    Args:
        course_id: 课程 id
        node_index: 节点序号
        patch: 要改的字段，只接受 EDITABLE_NODE_FIELDS 里的键

    Returns:
        更新后的节点；节点不存在返回 None

    Raises:
        ValueError: patch 里有不允许改的字段
    """
    illegal = set(patch.keys()) - EDITABLE_NODE_FIELDS
    if illegal:
        raise ValueError(
            f"不允许修改这些字段：{sorted(illegal)}。"
            f"可改的只有：{sorted(EDITABLE_NODE_FIELDS)}"
        )
    if not patch:
        return get_node(course_id, node_index)

    conn = get_conn()
    sets, params = [], []
    for key, value in patch.items():
        if key in ("key_points",):
            sets.append(f"{key}=?")
            params.append(json.dumps(value or [], ensure_ascii=False))
        else:
            sets.append(f"{key}=?")
            params.append("" if value is None else str(value))

    # 记录人工编辑痕迹：解析时可能被覆盖，所以要能看出来哪些是改过的
    sets.append("edited_at=?")
    params.append(time.time())

    params.extend([course_id, int(node_index)])
    cur = conn.execute(
        f"UPDATE video_nodes SET {', '.join(sets)} WHERE course_id=? AND node_index=?",
        params,
    )
    conn.commit()
    if cur.rowcount == 0:
        return None
    return get_node(course_id, node_index)
