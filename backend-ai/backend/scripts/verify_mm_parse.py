"""验证 mm_parse：真实的整视频 → 结构化知识点。
用法：设 DASHSCOPE_API_KEY 后运行。
"""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

if not os.getenv("DASHSCOPE_API_KEY"):
    print("缺少 DASHSCOPE_API_KEY")
    sys.exit(2)

from app.video import mm_parse  # noqa: E402

VIDEO = Path("app/data/uploads/ec43de926b76/original.mp4")

print("=" * 74)
print("mm_parse 端到端验证：整段 19 分钟视频 → 结构化知识点")
print("=" * 74)
print(f"视频: {VIDEO}  {VIDEO.stat().st_size/1024/1024:.1f}MB")
print()

t0 = time.time()
res = mm_parse.analyze_course_video(VIDEO)
wall = time.time() - t0

print(f"ok: {res.ok}")
if not res.ok:
    print(f"error: {res.error}")
    if res.raw_text:
        print(f"raw 前 500 字:\n{res.raw_text[:500]}")
    sys.exit(1)

d = res.to_dict()
print(f"节点数: {d['node_count']}")
print(f"上传 {d['upload_sec']}s + 分析 {d['analyze_sec']}s = {d['total_sec']}s（墙钟 {wall:.1f}s）")
print(f"tokens: in={d['input_tokens']} out={d['output_tokens']}")
print()

print("=" * 74)
print("产出知识点")
print("=" * 74)
for n in res.nodes:
    print(f"#{n.index}  [{n.start/60:.0f}:{n.start%60:04.1f} - {n.end/60:.0f}:{n.end%60:04.1f}]  "
          f"({n.duration:.0f}s)  {n.title}")
    print(f"    summary: {n.summary[:110]}")
    if n.key_points:
        print(f"    关键点({len(n.key_points)}): {n.key_points[0][:90]}")
    if n.slide_points:
        print(f"    课件({len(n.slide_points)}): {n.slide_points[0][:80]}")
    if n.teacher_additions:
        print(f"    老师补充({len(n.teacher_additions)}): {n.teacher_additions[0][:80]}")
    if n.visual_relations:
        print(f"    ★图示关系: {n.visual_relations[:120]}")
    else:
        print(f"    图示关系: (无)")
    print()

# 时间轴合理性检查
print("=" * 74)
print("时间轴校验")
print("=" * 74)
gaps, overlaps = [], []
for a, b in zip(res.nodes, res.nodes[1:]):
    if b.start > a.end + 1:
        gaps.append((a.index, b.index, b.start - a.end))
    elif b.start < a.end - 1:
        overlaps.append((a.index, b.index, a.end - b.start))
first, last = res.nodes[0], res.nodes[-1]
print(f"首节点起点: {first.start}s  （应≈0）")
print(f"末节点终点: {last.end}s  （应≈1144）")
print(f"时间空洞: {gaps if gaps else '无'}")
print(f"时间重叠: {overlaps if overlaps else '无'}")

with_visual = sum(1 for n in res.nodes if n.visual_relations)
print(f"带图示关系的节点: {with_visual}/{len(res.nodes)}")

# 落盘供后续比对
out = Path("eval_out/mm_parse_result.json")
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"\n结果已写入: {out}")
