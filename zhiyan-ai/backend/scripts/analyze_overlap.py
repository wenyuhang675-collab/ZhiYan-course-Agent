"""分析 OCR 节点与 MM 节点的重叠分布，用于定阈值。"""
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.video.mm_parse import ParsedNode  # noqa: E402
from app.video.mm_fuse import _overlap_ratio  # noqa: E402

CID = "ef0884f8-c52e-11f0-bbfe-d4939027e4ff"
db = sqlite3.connect("app/data/zhiyan.db")
db.row_factory = sqlite3.Row
ocr = [dict(r) for r in db.execute(
    "select node_index as idx,title,start_seconds as start,end_seconds as end "
    "from video_nodes where course_id=? order by node_index", (CID,))]

d = json.loads(Path("eval_out/mm_economy_result.json").read_text(encoding="utf-8"))
mm = [ParsedNode(index=i, start=n["start"], end=n["end"], title=n.get("title", ""))
      for i, n in enumerate(d["nodes"])]

print("=" * 78)
print("OCR 节点 -> 最佳 MM 节点的重叠比例")
print("=" * 78)
print(f"{'OCR':<18}{'时间':<16}{'最佳MM':<8}{'ratio':>7}  {'MM 标题'}")
print("-" * 78)

hit_count = {}
rows = []
for i, o in enumerate(ocr):
    s, e = o["start"], o["end"]
    scored = sorted(
        ((_overlap_ratio(s, e, m.start, m.end), j, m) for j, m in enumerate(mm)),
        key=lambda x: -x[0],
    )
    r, j, m = scored[0]
    rows.append((i, o, j, r, m))
    hit_count[j] = hit_count.get(j, 0) + 1
    print(f"{o['title'][:16]:<18}{s:>5.0f}-{e:<8.0f}{'#'+str(j):<8}{r:>7.2f}  {m.title[:26]}")

print()
print("=" * 78)
print("MM 节点被几个 OCR 节点选中")
print("=" * 78)
for j in sorted(hit_count):
    n = hit_count[j]
    flag = " ← 共享" if n > 1 else ""
    print(f"  MM#{j} 「{mm[j].title[:28]}」 被 {n} 个 OCR 节点选中{flag}")

print()
print("=" * 78)
print("结论")
print("=" * 78)
shared = {j: n for j, n in hit_count.items() if n > 1}
print(f"  被共享的 MM 节点: {shared if shared else '无'}")
print(f"  未使用的 MM 节点: {sorted(set(range(len(mm))) - set(hit_count))}")
print()
print("  分析：OCR 切 8 段、MM 切 8 段，但边界不同。")
print("  MM 有 3 个节点（PCB 相关）落在同一个 OCR 大节点里，")
print("  所以是「多个 MM -> 一个 OCR」，不是「一个 MM 被多个 OCR 抢」。")
print("  仅看 OCR 视角会误判为共享。")
