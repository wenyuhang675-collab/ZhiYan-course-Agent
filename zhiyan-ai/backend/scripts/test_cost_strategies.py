"""对比成本优化策略：在 3 分钟片段上测各种方案。

目的：找到「少调用 + 不截断」的平衡点。
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.video import mm  # noqa: E402

CLIP = Path(r"D:\rag\temp\clip3min.mp4")
client = mm.get_client()


def run(name: str, prompt: str) -> dict:
    t = time.time()
    try:
        r = client.analyze(CLIP, prompt)
    except Exception as exc:  # noqa: BLE001
        print(f"  {name}: 失败 {type(exc).__name__}: {str(exc)[:80]}")
        return {}
    dt = time.time() - t
    vtok = (r.usage or {}).get("input_tokens_details", {}).get("video_tokens", 0)
    out_ok = bool(r.content.strip())
    print(f"  {name}: in={r.input_tokens:,} out={r.output_tokens:,} {dt:.1f}s {'OK' if out_ok else 'EMPTY'}")
    return {"name": name, "in": r.input_tokens, "out": r.output_tokens, "sec": dt, "content": r.content}


print("=" * 72)
print(f"3 分钟片段成本对比测试  ({CLIP.stat().st_size/1024/1024:.1f} MB)")
print("=" * 72)

P_OUTLINE = """只输出知识点目录，每个知识点只要 start/end(mm:ss) 和 title(4~20字)。
按真实知识结构划分，一页 PPT 停一段。
只输出 JSON：{"nodes":[{"start":"00:00","end":"01:30","title":"..."}]}"""

P_FULL_LEAN = """把这段视频整理成知识点。每个知识点只给 4 项：
start/end(mm:ss)、title(4~20字)、summary(1-2句)、visual_relations(图示关系，没有填空串)。
最多 6 个知识点，严格精简。
只输出 JSON：{"nodes":[{"start":"00:00","end":"01:30","title":"...","summary":"...","visual_relations":""}]}"""

P_FULL = """把这段视频整理成结构化知识点。每个知识点给：
start/end、title、summary、key_points(3条)、slide_points(3条)、teacher_additions(2条)、visual_relations。
只输出 JSON：{"nodes":[{"start":"00:00","end":"01:30","title":"...","summary":"...",
"key_points":["..."],"slide_points":["..."],"teacher_additions":["..."],"visual_relations":""}]}"""

P_ONE = "用一句话概括这个视频。"

print("\n[1] 只出目录（最省，但信息少）")
a = run("outline", P_OUTLINE)

print("\n[2] 一次出全部但精简字段（关键候选）")
b = run("lean", P_FULL_LEAN)

print("\n[3] 一次出全部完整字段（原方案）")
c = run("full", P_FULL)

print("\n[4] 一句话（成本基线）")
d = run("one-line", P_ONE)

print()
print("=" * 72)
print("结论")
print("=" * 72)
if d:
    print(f"单次调用固定成本（video tokens）: {d['in']:,}  ← 这是地板，降不下去")
for r in (a, b):
    if r and d:
        print(f"{r['name']:10s}: {r['in']:,} tokens, {r['sec']:.1f}s, "
              f"相当于单次的 {r['in']/d['in']*100:.0f}%")

# 检查 lean 是否真的不截断
if b:
    txt = mm_parse_txt = b["content"]
    import re
    ok_json = False
    try:
        json.loads(re.sub(r"^```\w*\s*|\s*```$", "", txt.strip()))
        ok_json = True
    except Exception:
        pass
    print(f"\nlean 方案 JSON 完整: {ok_json}")
    print(f"lean 输出长度: {len(txt)} 字符")
    print(f"lean 前 400 字:\n{txt[:400]}")
