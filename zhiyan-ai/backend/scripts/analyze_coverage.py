"""分析纯替换结果的时间覆盖率。"""
import json
from pathlib import Path

d = json.loads(Path("eval_out/mm_only_result.json").read_text(encoding="utf-8"))
nodes = d["nodes"]
VIDEO = 1144.13

print("=" * 66)
print("时间覆盖分析")
print("=" * 66)
print(f"视频总时长: {VIDEO:.0f}s")
print(f"首起点:     {nodes[0]['start']:.0f}s")
print(f"末终点:     {nodes[-1]['end']:.0f}s")
print(f"覆盖率:     {nodes[-1]['end']/VIDEO:.1%}")
print(f"未覆盖:     {VIDEO - nodes[-1]['end']:.0f}s")
print()

print("=" * 66)
print("各节点时间分布")
print("=" * 66)
for n in nodes:
    print(f"  #{n['index']}  [{n['start']:6.0f} - {n['end']:6.0f}]  {n['duration']:5.0f}s  {n['title'][:24]}")

durs = [n["duration"] for n in nodes]
print()
print(f"平均 {sum(durs)/len(durs):.0f}s   最短 {min(durs):.0f}s   最长 {max(durs):.0f}s")
print()

# 空洞
gaps = []
for a, b in zip(nodes, nodes[1:]):
    if b["start"] > a["end"] + 1:
        gaps.append((a["index"], b["index"], b["start"] - a["end"]))
print("节点间空洞:", gaps if gaps else "无")
print()

print("=" * 66)
print("对比：OCR 管线的时间覆盖")
print("=" * 66)
import sqlite3

db = sqlite3.connect("app/data/zhiyan.db")
db.row_factory = sqlite3.Row
rows = db.execute(
    "select node_index,title,start_seconds,end_seconds from video_nodes "
    "where course_id=? order by node_index",
    ("ef0884f8-c52e-11f0-bbfe-d4939027e4ff",),
).fetchall()
print(f"  OCR 管线: {len(rows)} 个节点，末终点 {rows[-1]['end_seconds']:.0f}s，"
      f"覆盖率 {rows[-1]['end_seconds']/VIDEO:.1%}")
print()
print("结论：云端少覆盖了最后约 4 分钟（知识回顾 + 进程特征部分）")
