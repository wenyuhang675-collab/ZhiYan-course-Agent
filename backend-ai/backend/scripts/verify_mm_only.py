"""验证纯替换方案：云端多模态完全替代本地 OCR/ASR。

对比：
  - 耗时（云端 vs 本地）
  - 字段完整度
  - 内容质量
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.video import mm_only  # noqa: E402

VIDEO = Path("app/data/uploads/ec43de926b76/original.mp4")

print("=" * 76)
print("纯替换方案验证：云端多模态完全替代本地 OCR/ASR")
print("=" * 76)
print(f"视频: {VIDEO.name}  {VIDEO.stat().st_size/1024/1024:.1f} MB")
print()

t0 = time.time()
res = mm_only.parse_video_cloud(str(VIDEO))
wall = time.time() - t0

print(f"ok: {res.ok}    JSON 完整: {res.json_complete}")
if not res.ok:
    print(f"error: {res.error}")
    sys.exit(1)

print(f"节点数: {len(res.nodes)}")
print(f"墙钟 {wall:.1f}s  (上传 {res.upload_sec:.1f}s + 分析 {res.analyze_sec:.1f}s)")
print(f"tokens: in={res.input_tokens:,} out={res.output_tokens:,}")
print()

print("=" * 76)
print("字段完整度")
print("=" * 76)
print(f"{'#':<3}{'标题':<22}{'kp':>4}{'sp':>4}{'ta':>4}{'tm':>4}{'vr':>4}")
print("-" * 46)
for n in res.nodes:
    print(f"{n.index:<3}{n.title[:20]:<22}"
          f"{len(n.key_points):>4}{len(n.slide_points):>4}"
          f"{len(n.teacher_additions):>4}{len(n.terms):>4}"
          f"{'V' if n.visual_relations else '-':>4}")

stats = {
    "有 summary": sum(1 for n in res.nodes if n.summary),
    "有 key_points": sum(1 for n in res.nodes if n.key_points),
    "有 slide_points": sum(1 for n in res.nodes if n.slide_points),
    "有 teacher_additions": sum(1 for n in res.nodes if n.teacher_additions),
    "有 terms": sum(1 for n in res.nodes if n.terms),
    "有 visual_relations": sum(1 for n in res.nodes if n.visual_relations),
}
print()
for k, v in stats.items():
    print(f"  {k:<24}{v}/{len(res.nodes)}")

print()
print("=" * 76)
print("完整内容（前 3 个节点）")
print("=" * 76)
for n in res.nodes[:3]:
    print(f"\n#{n.index} {n.title}  [{n.start:.0f}-{n.end:.0f}s]")
    print(f"  总结: {n.summary[:120]}")
    print(f"  关键点: {n.key_points[:2]}")
    print(f"  PPT: {n.slide_points[:2]}")
    print(f"  老师补充: {n.teacher_additions[:1]}")
    print(f"  术语: {[t['term'] for t in n.terms]}")
    print(f"  ★图示: {n.visual_relations[:100]}")

# 时间轴校验
print()
print("=" * 76)
print("时间轴校验")
print("=" * 76)
first, last = res.nodes[0], res.nodes[-1]
gaps = [(a.index, b.index) for a, b in zip(res.nodes, res.nodes[1:]) if b.start > a.end + 1]
print(f"首起点 {first.start}s / 末终点 {last.end}s（视频 1144s）")
print(f"空洞: {gaps if gaps else '无'}")

# 耗时对比
print()
print("=" * 76)
print("耗时对比")
print("=" * 76)
LOCAL_EST = 420
print(f"本地管线（OCR+ASR+LLM）: 约 {LOCAL_EST}s  （ASR 319s 是主要耗时）")
print(f"云端多模态:              {wall:.0f}s")
print(f"加速比:                  {LOCAL_EST/wall:.1f}x")

out = Path("eval_out/mm_only_result.json")
out.write_text(json.dumps(res.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
print(f"\n结果已写入 {out}")
