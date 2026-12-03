"""验证：多模态能否一次性输出全部字段（替代本地管线的前提）。

如果能让模型输出 7 个字段而不截断，就能纯替换；
否则必须调整 max_tokens 或接受字段损失。
"""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.video import mm  # noqa: E402

VIDEO = Path("app/data/uploads/ec43de926b76/original.mp4")

# 要求输出与现有 video_nodes 完全对齐的 7 个字段
FULL_PROMPT = """把这段课程视频整理成知识点。每个知识点必须包含以下 7 个字段：

- start / end：起止时间 mm:ss
- title：标题 4~20 字
- summary：2-3 句话概括
- key_points：3 条关键点，每条一句话
- slide_points：课件上写的原文，最多 3 条
- teacher_additions：老师额外讲的例子/强调，最多 2 条（课件上没有的）
- terms：术语表，最多 3 个，形如 [{"term":"PCB","meaning":"进程控制块"}]
- visual_relations：画面里的图示关系（文字识别得不到），没有填空字符串

限制：最多 8 个知识点。严格精简，每条内容控制在 25 字内。
只输出 JSON，不要 markdown 代码块：
{"nodes":[{"start":"00:00","end":"01:30","title":"...","summary":"...",
"key_points":["..."],"slide_points":["..."],"teacher_additions":["..."],
"terms":[{"term":"...","meaning":"..."}],"visual_relations":""}]}
"""

print("=" * 74)
print("验证：多模态能否一次输出全部 7 个字段")
print("=" * 74)
print(f"max_tokens = {mm.DASHSCOPE_MAX_TOKENS}")

client = mm.get_client()
t0 = time.time()
r = client.analyze(VIDEO, FULL_PROMPT, use_cache=True)
dt = time.time() - t0

print(f"\n调用完成 {dt:.1f}s")
print(f"  input_tokens  = {r.input_tokens:,}")
print(f"  output_tokens = {r.output_tokens:,}")
print(f"  缓存命中      = {r.usage.get('cache_hit', False)}")
print(f"  输出长度      = {len(r.content)} 字符")
print()

# 解析
from app.video.mm_parse import parse_nodes_payload  # noqa: E402

nodes = parse_nodes_payload(r.content)
print(f"解析出节点数: {len(nodes)}")

if not nodes:
    print("\n✗ 解析失败，原始输出前 600 字：")
    print(r.content[:600])
    sys.exit(1)

print()
print("=" * 74)
print("字段完整度检查")
print("=" * 74)
print(f"{'#':<3}{'标题':<24}{'kp':>4}{'sp':>4}{'ta':>4}{'tm':>4}{'vr':>4}")
print("-" * 50)
for n in nodes:
    print(f"{n.index:<3}{n.title[:22]:<24}"
          f"{len(n.key_points):>4}{len(n.slide_points):>4}"
          f"{len(n.teacher_additions):>4}"
          f"{'?' if not hasattr(n,'terms') else len(getattr(n,'terms',[])):>4}"
          f"{'✓' if n.visual_relations else '✗':>4}")

print()
print("=" * 74)
print("JSON 是否完整（截断检测）")
print("=" * 74)
raw = r.content.strip()
if raw.startswith("```"):
    import re
    raw = re.sub(r"^```\w*\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
try:
    data = json.loads(raw)
    print(f"  ✓ JSON 完整，含 {len(data.get('nodes', []))} 个节点")
    complete = True
except json.JSONDecodeError as e:
    print(f"  ✗ JSON 不完整: {e}")
    complete = False

print()
print("=" * 74)
if complete and nodes:
    print("✓ 可以纯替换：一次调用拿到全部字段")
    # 统计
    with_kp = sum(1 for n in nodes if n.key_points)
    with_vr = sum(1 for n in nodes if n.visual_relations)
    print(f"  有 key_points: {with_kp}/{len(nodes)}")
    print(f"  有 visual_relations: {with_vr}/{len(nodes)}")
else:
    print("✗ 不能纯替换：需要提高 max_tokens 或分段")
print("=" * 74)
