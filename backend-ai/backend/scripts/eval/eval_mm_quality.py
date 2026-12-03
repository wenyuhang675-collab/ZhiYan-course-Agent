"""多模态解析质量评估：与现有 OCR/ASR 管线对比。

评估维度（每个都要可量化）：
  1. 结构化程度    —— 输出是「结构化字段」还是「一堆散字」
  2. 图示关系覆盖  —— 能否描述图里的关系（OCR 的绝对盲区）
  3. 时间轴质量    —— 首尾覆盖、空洞、重叠、平均时长合理性
  4. 内容完整性    —— 关键点/术语是否覆盖视频主要考点
  5. 标题可读性    —— 标题是否是通顺中文（OCR 常出错字）

数据来源：
  - 多模态：eval_out/mm_economy_result.json（8 个节点）
  - 现有 OCR 管线：从 SQLite video_nodes 读（同课程 8 个节点）

不花钱——纯读取已有结果做对比分析。
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

COURSE_ID = "ef0884f8-c52e-11f0-bbfe-d4939027e4ff"  # 进程管理（012）
DB = Path("app/data/zhiyan.db")
MM_RESULT = Path("eval_out/mm_economy_result.json")
VIDEO_DURATION = 1144.13

# 常见 OCR 错字模式（实测遇到过的）
OCR_TYPO_PATTERNS = [
    ("进积", "进程"), ("讲积", "进程"), ("细成", "组成"),
    ("织书", "组成"), ("织式", "组成"), ("约织", "组成"),
    ("DCR", "PCB"),
]


def load_mm() -> list[dict]:
    d = json.loads(MM_RESULT.read_text(encoding="utf-8"))
    return d["nodes"]


def load_ocr() -> list[dict]:
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    rows = db.execute(
        """select node_index, title, start_seconds, end_seconds, summary,
                  key_points, terms, slide_text, narration, teacher_additions
           from video_nodes where course_id=? order by node_index""",
        (COURSE_ID,),
    ).fetchall()
    return [dict(r) | {
        "key_points": json.loads(r["key_points"] or "[]"),
        "terms": json.loads(r["terms"] or "[]"),
        "teacher_additions": json.loads(r["teacher_additions"] or "[]"),
    } for r in rows]


def has_typo(text: str) -> list[str]:
    """返回命中的错字对。"""
    return [f"{a}→{b}" for a, b in OCR_TYPO_PATTERNS if a in (text or "")]


def timeline_quality(nodes: list[dict], key_start="start", key_end="end") -> dict:
    if not nodes:
        return {}
    starts = [float(n[key_start]) for n in nodes]
    ends = [float(n[key_end]) for n in nodes]
    gaps, overlaps = [], []
    for i in range(1, len(nodes)):
        if starts[i] > ends[i - 1] + 1:
            gaps.append(round(starts[i] - ends[i - 1], 1))
        elif starts[i] < ends[i - 1] - 1:
            overlaps.append(round(ends[i - 1] - starts[i], 1))
    durs = [ends[i] - starts[i] for i in range(len(nodes))]
    return {
        "count": len(nodes),
        "first_start": starts[0],
        "last_end": ends[-1],
        "coverage": round((ends[-1] - starts[0]) / VIDEO_DURATION, 3),
        "gaps": gaps,
        "overlaps": overlaps,
        "avg_duration": round(sum(durs) / len(durs), 1),
        "min_duration": round(min(durs), 1),
        "max_duration": round(max(durs), 1),
    }


def main() -> int:
    mm_nodes = load_mm()
    ocr_nodes = load_ocr()

    print("=" * 76)
    print("多模态解析质量评估")
    print("=" * 76)
    print(f"课程: 进程管理（012）  视频时长: {VIDEO_DURATION:.0f}s")
    print(f"多模态节点: {len(mm_nodes)}    OCR 管线节点: {len(ocr_nodes)}")
    print()

    report: dict = {}

    # ---------------- 1. 结构化程度 ----------------
    print("=" * 76)
    print("1. 结构化程度")
    print("=" * 76)
    mm_has_summary = sum(1 for n in mm_nodes if n.get("summary"))
    ocr_has_summary = sum(1 for n in ocr_nodes if (n.get("summary") or "").strip())
    mm_has_visual = sum(1 for n in mm_nodes if n.get("visual_relations"))
    ocr_has_teacher = sum(1 for n in ocr_nodes if n.get("teacher_additions"))

    print(f"{'字段':<22}{'多模态':>10}{'OCR管线':>12}")
    print("-" * 46)
    print(f"{'有 summary':<22}{mm_has_summary:>10}{ocr_has_summary:>12}")
    print(f"{'有图示关系':<22}{mm_has_visual:>10}{'0（能力缺失）':>12}")
    print(f"{'有老师补充':<22}{'—（精简模式）':>10}{ocr_has_teacher:>12}")
    print(f"{'有 key_points':<22}{'—（精简模式）':>10}{sum(1 for n in ocr_nodes if n.get('key_points')):>12}")
    print()
    report["structure"] = {
        "mm_summary": mm_has_summary,
        "ocr_summary": ocr_has_summary,
        "mm_visual": mm_has_visual,
        "ocr_visual": 0,
    }

    # ---------------- 2. 图示关系（核心差异）----------------
    print("=" * 76)
    print("2. 图示关系覆盖（OCR 的绝对盲区）")
    print("=" * 76)
    print(f"多模态: {mm_has_visual}/{len(mm_nodes)} 个节点描述了图示关系")
    print()
    for n in mm_nodes:
        if n.get("visual_relations"):
            print(f"  #{n['index']} {n['title'][:24]}")
            print(f"      {n['visual_relations'][:110]}")
    print()
    report["visual_relations"] = {"mm_count": mm_has_visual, "ocr_count": 0}

    # ---------------- 3. 时间轴质量 ----------------
    print("=" * 76)
    print("3. 时间轴质量")
    print("=" * 76)
    mm_tl = timeline_quality(mm_nodes)
    ocr_tl = timeline_quality(ocr_nodes, "start_seconds", "end_seconds")

    print(f"{'指标':<20}{'多模态':>14}{'OCR管线':>14}")
    print("-" * 48)
    for k, label in [
        ("count", "节点数"), ("first_start", "首起点(s)"), ("last_end", "末终点(s)"),
        ("coverage", "覆盖率"), ("avg_duration", "平均时长(s)"),
        ("min_duration", "最短(s)"), ("max_duration", "最长(s)"),
        ("gaps", "空洞数"), ("overlaps", "重叠数"),
    ]:
        mv = mm_tl.get(k)
        ov = ocr_tl.get(k)
        if isinstance(mv, list):
            mv = len(mv)
        if isinstance(ov, list):
            ov = len(ov)
        print(f"{label:<20}{str(mv):>14}{str(ov):>14}")
    print()
    report["timeline"] = {"mm": mm_tl, "ocr": ocr_tl}

    # ---------------- 4. 标题可读性 ----------------
    print("=" * 76)
    print("4. 标题可读性（错字检测）")
    print("=" * 76)
    mm_typos = [(n["index"], n["title"], has_typo(n["title"])) for n in mm_nodes]
    mm_typos = [x for x in mm_typos if x[2]]
    ocr_typos = [(n["node_index"], n["title"], has_typo(n["title"])) for n in ocr_nodes]
    ocr_typos = [x for x in ocr_typos if x[2]]

    print(f"多模态错字节点: {len(mm_typos)}/{len(mm_nodes)}")
    for idx, t, pats in mm_typos:
        print(f"  #{idx} 「{t}」 ← {pats}")
    print(f"OCR 错字节点: {len(ocr_typos)}/{len(ocr_nodes)}")
    for idx, t, pats in ocr_typos:
        print(f"  #{idx} 「{t}」 ← {pats}")
    print()
    report["typos"] = {"mm": len(mm_typos), "ocr": len(ocr_typos)}

    # ---------------- 5. 知识点覆盖对比 ----------------
    print("=" * 76)
    print("5. 知识点覆盖对比")
    print("=" * 76)
    print(f"{'#':<3}{'多模态标题':<30}{'OCR 标题':<30}")
    print("-" * 70)
    for i in range(max(len(mm_nodes), len(ocr_nodes))):
        mmt = mm_nodes[i]["title"][:26] if i < len(mm_nodes) else "—"
        oot = ocr_nodes[i]["title"][:26] if i < len(ocr_nodes) else "—"
        print(f"{i:<3}{mmt:<30}{oot:<30}")
    print()

    # 关键考点覆盖（人工定义的本课核心概念）
    KEY_CONCEPTS = ["进程", "程序", "PCB", "PID", "程序段", "数据段",
                    "动态性", "并发性", "独立性", "异步性"]
    print("核心考点覆盖检查：")
    mm_all = " ".join(
        (n.get("title","") + " " + n.get("summary","") + " " + n.get("visual_relations",""))
        for n in mm_nodes
    )
    ocr_all = " ".join(
        (n.get("title","") + " " + (n.get("summary") or "") + " " +
         " ".join(n.get("key_points") or []) + " " + (n.get("slide_text") or ""))
        for n in ocr_nodes
    )
    mm_hit = [c for c in KEY_CONCEPTS if c in mm_all]
    ocr_hit = [c for c in KEY_CONCEPTS if c in ocr_all]
    print(f"{'考点':<12}{'多模态':>8}{'OCR':>8}")
    print("-" * 30)
    for c in KEY_CONCEPTS:
        print(f"{c:<12}{'✓' if c in mm_hit else '✗':>8}{'✓' if c in ocr_hit else '✗':>8}")
    print()
    print(f"覆盖率: 多模态 {len(mm_hit)}/{len(KEY_CONCEPTS)} = {len(mm_hit)/len(KEY_CONCEPTS):.0%}"
          f"   OCR {len(ocr_hit)}/{len(KEY_CONCEPTS)} = {len(ocr_hit)/len(KEY_CONCEPTS):.0%}")
    print()
    report["concept_coverage"] = {
        "mm": len(mm_hit) / len(KEY_CONCEPTS),
        "ocr": len(ocr_hit) / len(KEY_CONCEPTS),
        "mm_missing": [c for c in KEY_CONCEPTS if c not in mm_hit],
        "ocr_missing": [c for c in KEY_CONCEPTS if c not in ocr_hit],
    }

    # ---------------- 汇总 ----------------
    print("=" * 76)
    print("汇总")
    print("=" * 76)
    rows = [
        ("节点数", len(mm_nodes), len(ocr_nodes), "持平"),
        ("图示关系覆盖", f"{mm_has_visual}/{len(mm_nodes)}", "0（做不到）", "多模态胜"),
        ("标题错字", len(mm_typos), len(ocr_typos),
         "持平" if len(mm_typos) == len(ocr_typos)
         else ("多模态胜" if len(mm_typos) < len(ocr_typos) else "OCR 胜")),
        ("时间轴空洞", len(mm_tl.get("gaps", [])), len(ocr_tl.get("gaps", [])), "持平"),
        ("考点覆盖", f"{len(mm_hit)}/{len(KEY_CONCEPTS)}", f"{len(ocr_hit)}/{len(KEY_CONCEPTS)}",
         "持平" if len(mm_hit) == len(ocr_hit)
         else ("多模态胜" if len(mm_hit) > len(ocr_hit) else "OCR 胜")),
        ("字段丰富度", "4 项", "7 项", "OCR 胜（含 key_points/terms）"),
        ("单门课成本", "¥0.25", "¥0（本地）", "OCR 胜"),
    ]
    print(f"{'维度':<16}{'多模态':>14}{'OCR管线':>16}{'结论':>22}")
    print("-" * 70)
    for a, b, c, d in rows:
        print(f"{a:<16}{str(b):>14}{str(c):>16}{d:>22}")
    print()

    out = Path("eval_out/quality_eval.json")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"报告已写入: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
