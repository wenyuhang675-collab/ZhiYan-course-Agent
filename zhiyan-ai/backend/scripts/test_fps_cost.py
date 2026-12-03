"""测 fps 对 video_tokens 的影响（成本优化的核心杠杆）。"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.video import mm  # noqa: E402

PATH = Path("app/data/uploads/ec43de926b76/original.mp4")
PROMPT = "用一句话概括这个视频，20字以内。"

client = mm.get_client()
print("fps 对 video_tokens 的影响（同一视频，短 prompt）")
print("-" * 72)
print(f"{'fps':>6} {'video_tokens':>14} {'总input':>10} {'耗时':>8}  ok")
print("-" * 72)

results = {}
for fps in [None, 0.25, 0.5, 1.0]:
    try:
        t = time.time()
        r = client.analyze(PATH, PROMPT, fps=fps)
        dt = time.time() - t
        vtok = (r.usage or {}).get("input_tokens_details", {}).get("video_tokens", 0)
        results[str(fps)] = vtok
        print(f"{str(fps):>6} {vtok:>14,} {r.input_tokens:>10,} {dt:>7.1f}s  {r.ok}")
    except Exception as exc:  # noqa: BLE001
        print(f"{str(fps):>6}  失败: {type(exc).__name__}: {str(exc)[:60]}")

print("-" * 72)
base = results.get("None") or 1
for k, v in results.items():
    print(f"  fps={k:5s}  是默认的 {v/base*100:.0f}%  （省 {(1-v/base)*100:.0f}%）")
