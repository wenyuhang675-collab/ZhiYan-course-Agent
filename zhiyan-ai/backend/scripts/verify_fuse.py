"""用真实数据验证融合效果：OCR 管线节点 + 多模态节点。

不调用 API，纯读取已有数据。
"""
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.video.mm_fuse import FuseStats, fuse  # noqa: E402
from app.video.mm_parse import ParsedNode  # noqa: E402

COURSE_ID = "ef0884f8-c52e-11f0-bbfe-d4939027e4ff"
DB = Path("app/data/zhiyan.db")
MM = Path("eval_out/mm_economy_result.json")


def load_ocr():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    rows = db.execute(
        """select node_index as idx, title, start_seconds as start, end_seconds as end,
                  summary, key_points, terms, slide_text, narration, teacher_additions
           from video_nodes where course_id=? order by node_index""",
        (COURSE_ID,),
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["key_points"] = json.loads(d["key_points"] or "[]")
        d["terms"] = json.loads(d["terms"] or "[]")
        d["teacher_additions"] = json.loads(d["teacher_additions"] or "[]")
        out.append(d)
    return out


def load_mm():
    d = json.loads(MM.read_text(encoding="utf-8"))
    return [
        ParsedNode(
            index=n["index"], start=n["start"], end=n["end"],
            title=n.get("title", ""), summary=n.get("summary", ""),
            visual_relations=n.get("visual_relations", ""),
        )
        for n in d["nodes"]
    ]


ocr = load_ocr()
mmn = load_mm()

print("=" * 76)
print("融合效果验证")
print("=" * 76)
print(f"OCR 管线节点: {len(ocr)}   多模态节点: {len(mmn)}")
print()

# ---------------- 模式一：enrich ----------------
print("=" * 76)
print("模式一 enrich（以 OCR 为骨架，回填图示关系）")
print("=" * 76)
merged1, stats1 = fuse(ocr, mmn, mode="enrich")
print(f"  {stats1.summary()}")
print(f"  未匹配的 OCR 节点: {stats1.unmatched_ocr or '无'}")
print(f"  未使用的多模态节点: {stats1.unmatched_mm or '无'}")
print()
print(f"  {'#':<3}{'OCR 标题':<22}{'图示关系':>8}  多模态对照标题")
print("  " + "-" * 68)
for n in merged1:
    has = "✓" if n.get("visual_relations") else "✗"
    mmt = n.get("mm_title", "—")[:22]
    print(f"  {n['idx']:<3}{n['title'][:20]:<22}{has:>8}  {mmt}")
print()

# ---------------- 模式二：replace ----------------
print("=" * 76)
print("模式二 replace（以多模态为骨架，并 OCR 字段）")
print("=" * 76)
merged2, stats2 = fuse(ocr, mmn, mode="replace")
print(f"  {stats2.summary()}")
print(f"  未匹配的多模态节点: {stats2.unmatched_mm or '无'}")
print(f"  未被使用的 OCR 节点: {stats2.unmatched_ocr or '无'}")
print()
print(f"  {'#':<3}{'多模态标题':<26}{'PPT原文':>8}{'关键点':>7}{'术语':>6}{'讲解':>6}")
print("  " + "-" * 70)
for n in merged2:
    print(f"  {n['index']:<3}{n['title'][:24]:<26}"
          f"{('✓' if n['slide_text'] else '✗'):>8}"
          f"{len(n['key_points']):>7}"
          f"{len(n['terms']):>6}"
          f"{('✓' if n['narration'] else '✗'):>6}")
print()

# ---------------- 对比 ----------------
print("=" * 76)
print("两种模式对比")
print("=" * 76)
print(f"{'指标':<24}{'OCR原始':>12}{'enrich':>12}{'replace':>12}")
print("-" * 62)


def count(nodes, key, alt=None):
    n = 0
    for x in nodes:
        v = x.get(key) if alt is None else x.get(alt)
        if v:
            n += 1
    return n


rows = [
    ("节点数", len(ocr), len(merged1), len(merged2)),
    ("有图示关系", 0, count(merged1, "visual_relations"), count(merged2, "visual_relations")),
    ("有 PPT 原文", count(ocr, "slide_text"), count(merged1, "slide_text"), count(merged2, "slide_text")),
    ("有关键点", count(ocr, "key_points"), count(merged1, "key_points"), count(merged2, "key_points")),
    ("有术语", count(ocr, "terms"), count(merged1, "terms"), count(merged2, "terms")),
    ("有老师补充", count(ocr, "teacher_additions"),
     count(merged1, "teacher_additions"), count(merged2, "teacher_additions")),
    ("有讲解原文", count(ocr, "narration"), count(merged1, "narration"), count(merged2, "narration")),
]
for a, b, c, d in rows:
    print(f"{a:<24}{b:>12}{c:>12}{d:>12}")
print()

# ---------------- 看一个融合实例 ----------------
print("=" * 76)
print("融合实例（replace 模式，第 2 个节点）")
print("=" * 76)
if len(merged2) > 2:
    n = merged2[2]
    print(f"标题: {n['title']}")
    print(f"时间: {n['start']:.0f}s - {n['end']:.0f}s")
    print(f"总结: {n['summary'][:150]}")
    print(f"★ 图示关系: {n['visual_relations'][:150]}")
    print(f"PPT 原文: {n['slide_text'][:150]}")
    print(f"关键点({len(n['key_points'])}): {n['key_points'][:2]}")
    print(f"术语({len(n['terms'])}): {[t.get('term') for t in n['terms'][:5]]}")
    print(f"老师补充({len(n['teacher_additions'])}): {n['teacher_additions'][:1]}")

# 存盘
out = Path("eval_out/fuse_result.json")
out.write_text(json.dumps({
    "enrich": {"stats": stats1.to_dict(), "nodes": merged1},
    "replace": {"stats": stats2.to_dict(), "nodes": merged2},
}, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"\n结果已写入 {out}")
