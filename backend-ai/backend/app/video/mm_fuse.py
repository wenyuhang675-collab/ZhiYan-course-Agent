"""多模态与 OCR/ASR 管线的融合。

为什么要融合（2026-12-03 质量评估结论）：

  多模态独有：visual_relations（图示关系）、更细的切分、更具体的标题
  OCR 独有  ：slide_points、narration、key_points、terms、teacher_additions（全本地免费）

  两者打平的：节点数、时间轴质量、标题错字、考点覆盖

  所以最优解不是二选一，而是「多模态补盲区 + OCR 管线的字段全保留」。

融合策略（两档）：

  ┌─ MODE_ENRICH（默认，推荐）────────────────────────────┐
  │ 以 OCR 管线的节点为骨架（它有完整字段）                  │
  │ 只把多模态的 visual_relations 按时间重叠回填进去         │
  │ 成本：OCR 管线 ¥0 + 多模态 ¥0.25                        │
  │ 适用：已有 OCR 解析结果的存量课程（增量增强）            │
  └──────────────────────────────────────────────────────┘

  ┌─ MODE_REPLACE（更激进）──────────────────────────────┐
  │ 以多模态的节点为骨架（切分更细、标题更准）              │
  │ 把 OCR 节点的 slide_points/narration 等按重叠度并过去   │
  │ 成本：同上                                             │
  │ 适用：新课程，希望用多模态的切分质量                    │
  └──────────────────────────────────────────────────────┘
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Literal

from .mm_parse import ParsedNode

log = logging.getLogger("zhiyan.mm_fuse")

# 时间重叠比例低于这个值，认为两个节点不是同一段，不融合
MIN_OVERLAP_RATIO = 0.3

FuseMode = Literal["enrich", "replace"]


def _overlap(a_start: float, a_end: float, b_start: float, b_end: float) -> float:
    """两个区间的重叠秒数。"""
    return max(0.0, min(a_end, b_end) - max(a_start, b_start))


def _overlap_ratio(a_start: float, a_end: float, b_start: float, b_end: float) -> float:
    """重叠秒数 / 较短那个区间的长度。

    用「较短区间」做分母而非并集：一个 14 秒的封面页落在 200 秒的大节点里，
    仍然应该被认为「完全被覆盖」，而不是算成 7%。
    """
    a_len = max(a_end - a_start, 0.1)
    b_len = max(b_end - b_start, 0.1)
    return _overlap(a_start, a_end, b_start, b_end) / min(a_len, b_len)


@dataclass
class FuseStats:
    """融合统计，便于评估与排查。"""

    ocr_count: int = 0
    mm_count: int = 0
    merged_count: int = 0
    visual_filled: int = 0
    detail_filled: int = 0
    unmatched_ocr: list[int] = field(default_factory=list)
    unmatched_mm: list[int] = field(default_factory=list)
    # 被多个 OCR 节点共享的多模态节点（index -> 共享数）
    shared_mm: dict[int, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ocr_count": self.ocr_count,
            "mm_count": self.mm_count,
            "merged_count": self.merged_count,
            "visual_filled": self.visual_filled,
            "detail_filled": self.detail_filled,
            "unmatched_ocr": self.unmatched_ocr,
            "unmatched_mm": self.unmatched_mm,
            "shared_mm": self.shared_mm,
        }

    def summary(self) -> str:
        return (
            f"OCR {self.ocr_count} 节点 + 多模态 {self.mm_count} 节点 "
            f"→ {self.merged_count} 个知识点；"
            f"回填图示关系 {self.visual_filled} 个，"
            f"回填细节 {self.detail_filled} 个"
        )


def fuse_enrich(
    ocr_nodes: list[dict[str, Any]],
    mm_nodes: list[ParsedNode],
    min_ratio: float = MIN_OVERLAP_RATIO,
) -> tuple[list[dict[str, Any]], FuseStats]:
    """模式一：以 OCR 节点为骨架，回填多模态的 visual_relations。

    Args:
        ocr_nodes: OCR 管线的节点，每个含 start/end/slide_text/narration 等
        mm_nodes: 多模态解析出的节点
        min_ratio: 最低重叠比例，低于此值不融合

    Returns:
        (融合后的节点列表, 统计)
    """
    stats = FuseStats(ocr_count=len(ocr_nodes), mm_count=len(mm_nodes))

    # 预先为每个 OCR 节点找最佳匹配的多模态节点（一次匹配，避免重复使用）
    # 用「列表位置」而不是 ParsedNode.index 做唯一键——
    # 外部数据里的 index 可能是错的（实测有一份数据 8 个节点 index 全是 0）。
    matched: dict[int, tuple[int, ParsedNode, float]] = {}
    for i, node in enumerate(ocr_nodes):
        s, e = float(node.get("start") or 0), float(node.get("end") or 0)
        if e <= s:
            continue
        best_pos, best, best_ratio = -1, None, 0.0
        for pos, mmn in enumerate(mm_nodes):
            ratio = _overlap_ratio(s, e, mmn.start, mmn.end)
            if ratio > best_ratio:
                best_pos, best, best_ratio = pos, mmn, ratio
        if best is not None and best_ratio >= min_ratio:
            matched[i] = (best_pos, best, best_ratio)
        else:
            stats.unmatched_ocr.append(i)

    # 统计每个多模态节点被几个 OCR 节点共享。
    # 共享本身是正常的（切分边界不同），但「同一段视觉描述重复贴到多个知识点上」
    # 会让内容雷同，所以要记录共享度，让调用方决定是否降权。
    share_count: dict[int, int] = {}
    for _, (pos, _m, _r) in matched.items():
        share_count[pos] = share_count.get(pos, 0) + 1

    used_mm: set[int] = set()
    out: list[dict[str, Any]] = []
    for i, node in enumerate(ocr_nodes):
        item = dict(node)
        hit = matched.get(i)
        if hit:
            pos, mmn, ratio = hit
            shared = share_count.get(pos, 1)
            # 共享时折减置信度（不是跳过）。
            # 实测：共享往往是 OCR 切得过碎造成的——三个短节点完整落在
            # 一个 MM 节点内（ratio 全 1.00），而 MM 那边的切分才对应真实的一页 PPT。
            # 所以照常回填，但标出「这一页被拆成了几个 OCR 节点」。
            confidence = round(ratio / max(shared, 1) ** 0.5, 3) if shared > 1 else round(ratio, 3)
            used_mm.add(pos)
            item["mm_index"] = pos
            item["mm_overlap"] = round(ratio, 3)
            item["mm_confidence"] = confidence
            if shared > 1:
                item["mm_shared_by"] = shared
            if mmn.visual_relations:
                item["visual_relations"] = mmn.visual_relations
                stats.visual_filled += 1
            if mmn.title:
                item["mm_title"] = mmn.title
            if mmn.summary:
                item["mm_summary"] = mmn.summary
        out.append(item)

    stats.shared_mm = {k: v for k, v in share_count.items() if v > 1}

    stats.unmatched_mm = [p for p in range(len(mm_nodes)) if p not in used_mm]
    stats.merged_count = len(out)
    # 注意：允许一个多模态节点被多个 OCR 节点共享——两边切分边界不同，
    # 一个 MM 节点覆盖多个 OCR 节点是正常的，不算错误。
    log.info("融合(enrich) 完成：%s", stats.summary())
    return out, stats


def fuse_replace(
    ocr_nodes: list[dict[str, Any]],
    mm_nodes: list[ParsedNode],
    min_ratio: float = MIN_OVERLAP_RATIO,
) -> tuple[list[dict[str, Any]], FuseStats]:
    """模式二：以多模态节点为骨架（切分更细），把 OCR 的字段并过去。

    每个多模态节点可能对应多个 OCR 节点（多模态切得更细时），
    这时把 OCR 节点的字段**拼接**起来。

    这是质量更好的方案，因为多模态的切分经过了质量评估验证：
      - 更细（OCR 有个 474 秒的节点，多模态拆成 307+154）
      - 标题更具体（「PCB：进程的唯一标识」vs「进程的机制」）
    """
    stats = FuseStats(ocr_count=len(ocr_nodes), mm_count=len(mm_nodes))

    out: list[dict[str, Any]] = []
    used_ocr: set[int] = set()

    for pos, mmn in enumerate(mm_nodes):
        slide_parts: list[str] = []
        narr_parts: list[str] = []
        kp: list[str] = []
        terms: list[dict] = []
        adds: list[str] = []
        matched_any = False
        best_ratio = 0.0

        for i, node in enumerate(ocr_nodes):
            s, e = float(node.get("start") or 0), float(node.get("end") or 0)
            if e <= s:
                continue
            ratio = _overlap_ratio(mmn.start, mmn.end, s, e)
            if ratio < min_ratio:
                continue
            matched_any = True
            used_ocr.add(i)
            best_ratio = max(best_ratio, ratio)

            if node.get("slide_text"):
                slide_parts.append(str(node["slide_text"]).strip())
            if node.get("narration"):
                narr_parts.append(str(node["narration"]).strip())
            kp.extend(x for x in (node.get("key_points") or []) if x not in kp)
            adds.extend(x for x in (node.get("teacher_additions") or []) if x not in adds)
            for t in node.get("terms") or []:
                if isinstance(t, dict) and t not in terms:
                    terms.append(t)

        item: dict[str, Any] = {
            "index": len(out),      # 按输出顺序重编号，不依赖源数据的 index
            "mm_index": pos,
            "start": mmn.start,
            "end": mmn.end,
            "title": mmn.title,
            "summary": mmn.summary,
            "visual_relations": mmn.visual_relations,
            "slide_text": "\n".join(slide_parts),
            "narration": "\n".join(narr_parts),
            "key_points": kp,
            "terms": terms,
            "teacher_additions": adds,
            "mm_overlap": round(best_ratio, 3),
        }
        if mmn.visual_relations:
            stats.visual_filled += 1
        if kp or slide_parts:
            stats.detail_filled += 1
        if not matched_any:
            stats.unmatched_mm.append(pos)
        out.append(item)

    stats.unmatched_ocr = [i for i in range(len(ocr_nodes)) if i not in used_ocr]
    stats.merged_count = len(out)
    log.info("融合(replace) 完成：%s", stats.summary())
    return out, stats


def fuse(
    ocr_nodes: list[dict[str, Any]],
    mm_nodes: list[ParsedNode],
    mode: FuseMode = "enrich",
    min_ratio: float = MIN_OVERLAP_RATIO,
) -> tuple[list[dict[str, Any]], FuseStats]:
    """融合入口。

    Args:
        mode:
          - "enrich"  以 OCR 为骨架，回填图示关系（保守，推荐存量课程）
          - "replace" 以多模态为骨架，并回 OCR 字段（激进，推荐新课程）
    """
    if mode == "replace":
        return fuse_replace(ocr_nodes, mm_nodes, min_ratio)
    return fuse_enrich(ocr_nodes, mm_nodes, min_ratio)
