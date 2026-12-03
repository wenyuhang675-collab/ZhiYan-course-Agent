"""实测经济方案：19 分钟完整视频，一次调用出全部知识点。"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.video import mm_cost  # noqa: E402

VIDEO = Path("app/data/uploads/ec43de926b76/original.mp4")

print("=" * 74)
print("经济方案实测：19 分钟视频，一次调用")
print("=" * 74)
print(f"配置: {mm_cost.PRESET_ECONOMY.describe()}")
print()

t0 = time.time()
res = mm_cost.analyze_with_budget(VIDEO, mm_cost.PRESET_ECONOMY)
wall = time.time() - t0

print(f"ok: {res.ok}   节点数: {len(res.nodes)}")
if not res.ok:
    print(f"error: {res.error}")
    if res.raw_text:
        print(f"raw 前 300: {res.raw_text[:300]}")
    sys.exit(1)

print(f"墙钟: {wall:.1f}s   上传 {res.upload_sec:.1f}s   分析 {res.analyze_sec:.1f}s")
print(f"tokens: in={res.input_tokens:,} out={res.output_tokens:,}")
print()

print("=" * 74)
print("产出的知识点")
print("=" * 74)
for n in res.nodes:
    print(f"#{n.index} [{n.start/60:.0f}:{n.start%60:04.1f}-{n.end/60:.0f}:{n.end%60:04.1f}] "
          f"({n.duration:.0f}s) {n.title}")
    print(f"    {n.summary[:100]}")
    if n.visual_relations:
        print(f"    ★ {n.visual_relations[:100]}")
    print()

# 校验
print("=" * 74)
print("校验")
print("=" * 74)
first, last = res.nodes[0], res.nodes[-1]
gaps = [(a.index, b.index, round(b.start - a.end, 1))
        for a, b in zip(res.nodes, res.nodes[1:]) if b.start > a.end + 1]
print(f"首起点 {first.start}s / 末终点 {last.end}s（视频 1144s）")
print(f"时间空洞: {gaps if gaps else '无'}")
print(f"带图示关系: {sum(1 for n in res.nodes if n.visual_relations)}/{len(res.nodes)}")
print(f"平均每节点时长: {sum(n.duration for n in res.nodes)/len(res.nodes):.0f}s")

# 存盘
out = Path("eval_out/mm_economy_result.json")
out.write_text(json.dumps(res.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
print(f"\n已写入 {out}")
