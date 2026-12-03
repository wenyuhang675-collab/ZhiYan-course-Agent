"""课程视频与知识点的接口。

对标架构文档 §3.4 的「进度对齐」：
  前端播放时拿到 currentSeconds → 调 /node-at 定位节点 → 展示该节点总结
  只有跨节点那一刻才发一次请求，不轮询。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from ..memory import store as db
from ..video import index as node_index
from ..video import store as nodes

router = APIRouter(prefix="/api/courses", tags=["courses"])


@router.get("")
async def list_courses() -> dict:
    """课程清单（含知识点数量与视频时长）。"""
    return {"courses": nodes.list_courses()}


@router.get("/stats")
async def stats() -> dict:
    """入库统计：课程数、知识点数、覆盖时长、向量索引量。"""
    return {**nodes.stats(), "vector": node_index.index_stats()}


@router.get("/search")
async def search(
    q: str = Query(..., description="检索词"),
    course_id: str | None = Query(None, description="限定某门课"),
    top_k: int = Query(5, ge=1, le=20),
) -> dict:
    """跨课程语义检索知识点，结果带时间戳（可跳转到视频对应位置）。"""
    return {"query": q, "results": node_index.search(q, course_id=course_id, top_k=top_k)}


@router.get("/{course_id}")
async def get_course(course_id: str) -> dict:
    course = nodes.get_course(course_id)
    if course is None:
        raise HTTPException(404, f"课程不存在: {course_id}")
    return course


@router.get("/{course_id}/nodes")
async def list_nodes(course_id: str) -> dict:
    """知识点列表（时间轴用）。"""
    course = nodes.get_course(course_id)
    if course is None:
        raise HTTPException(404, f"课程不存在: {course_id}")
    items = nodes.list_nodes(course_id)
    return {
        "course_id": course_id,
        "title": course["title"],
        "duration": course["duration"],
        "node_count": len(items),
        # 列表接口不带大字段，避免响应过大
        "nodes": [
            {
                "index": n["index"],
                "id": n["id"],
                "start": n["start"],
                "end": n["end"],
                "duration": n["duration"],
                "title": n["title"],
                "key_point_count": len(n["key_points"]),
                "merged_count": n["merged_count"],
                "ocr_confidence": n["ocr_confidence"],
                # 2026-12-03：多模态解析产出的图示关系。
                # 本地 OCR 拿不到这个（只能认字，看不出谁指向谁）。
                "visual_relations": n.get("visual_relations") or "",
            }
            for n in items
        ],
    }


@router.get("/{course_id}/nodes/{node_index}")
async def get_node(course_id: str, node_index: int) -> dict:
    """单个知识点的完整内容。"""
    node = nodes.get_node(course_id, node_index)
    if node is None:
        raise HTTPException(404, f"知识点不存在: {course_id}:{node_index}")
    return node


@router.get("/{course_id}/nodes/{node_index}/summary")
async def node_summary(course_id: str, node_index: int) -> dict:
    """节点级总结：视频播放到该节点时可调此接口展示。

    总结在解析阶段已生成并入库，这里直接返回，不产生额外 LLM 调用。
    """
    node = nodes.get_node(course_id, node_index)
    if node is None:
        raise HTTPException(404, f"知识点不存在: {course_id}:{node_index}")
    return {
        "node_id": node["id"],
        "course_id": course_id,
        "index": node["index"],
        "title": node["title"],
        "start": node["start"],
        "end": node["end"],
        "summary": node["summary"],
        "key_points": node["key_points"],
        "terms": node["terms"],
        "teacher_additions": node["teacher_additions"],
        "frame": node["frame"],
    }


@router.get("/{course_id}/node-at")
async def node_at(
    course_id: str,
    seconds: float = Query(..., ge=0, description="当前播放秒数"),
) -> dict:
    """定位某个播放时刻落在哪个知识点（进度对齐核心接口）。"""
    if nodes.get_course(course_id) is None:
        raise HTTPException(404, f"课程不存在: {course_id}")
    node = nodes.node_at(course_id, seconds)
    if node is None:
        return {"seconds": seconds, "node": None}
    return {
        "seconds": seconds,
        "node": {
            "index": node["index"],
            "id": node["id"],
            "title": node["title"],
            "start": node["start"],
            "end": node["end"],
            "summary": node["summary"],
            "key_points": node["key_points"],
            # 2026-12-03：多模态解析产出的「图示关系」。
            # 这是本地 OCR 拿不到的信息（OCR 只能认字，看不出谁指向谁）。
            "visual_relations": node.get("visual_relations") or "",
        },
    }

@router.delete("/{course_id}")
async def delete_course(course_id: str) -> dict:
    """删除课程的知识点与向量索引。

    <p>后台删除课程时调用，保证 MySQL 与 SQLite/Chroma 一致。
    不删资产文件（video_assets）——那是另一条链路，由 /api/assets/{id} 管理。
    """
    course = nodes.get_course(course_id)
    if course is None:
        # 幂等：已经不存在也返回成功，避免后台删除流程因重试失败
        return {"deleted": course_id, "node_count": 0, "indexed": 0, "already_absent": True}

    node_count = len(nodes.list_nodes(course_id))

    # 先删向量（依赖节点数据取 id），再删数据库
    indexed = node_index.delete_course_index(course_id)
    nodes.delete_course(course_id)

    return {
        "deleted": course_id,
        "node_count": node_count,
        "indexed": indexed,
        "already_absent": False,
    }

# ---------------------------------------------------------------- 人工校对（2026-12-03）


class NodePatch(BaseModel):
    """知识点可编辑字段。

    注意：**不包含** start/end —— 时间轴是解析产物，
    人工改会让播放器跳错位置。要改时间轴只能重解析。

    **不包含** terms/teacher_additions —— 从视频提取的，
    人工改容易失真，需要改应该重解析。
    """

    title: str | None = Field(None, max_length=200)
    summary: str | None = Field(None, max_length=2000)
    key_points: list[str] | None = None
    visual_relations: str | None = Field(None, max_length=1000)


@router.patch("/{course_id}/nodes/{node_index}")
async def update_node(course_id: str, node_index: int, patch: NodePatch) -> dict:
    """人工校对单个知识点（改标题/总结/关键点/图示关系）。

    <p>只更新传入的字段，未传的保持原样。
    <p>改动会写 edited_at 时间戳，便于区分「机器产出」和「人工修订」。
    """
    if nodes.get_course(course_id) is None:
        raise HTTPException(404, f"课程不存在: {course_id}")

    data = {k: v for k, v in patch.model_dump().items() if v is not None}
    if not data:
        raise HTTPException(400, "没有提供任何要修改的字段")

    try:
        updated = nodes.update_node(course_id, node_index, data)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    if updated is None:
        raise HTTPException(404, f"知识点不存在: {course_id}:{node_index}")

    # 内容改了要重建索引，否则检索还是旧内容
    try:
        node_index.index_course(course_id)
    except Exception as exc:  # noqa: BLE001 - 索引失败不影响本次修改
        return {"node": updated, "index_warning": str(exc)}

    return {"node": updated}
