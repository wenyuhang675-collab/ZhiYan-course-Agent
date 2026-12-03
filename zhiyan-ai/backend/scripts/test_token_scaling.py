import tempfile
"""验证：video_tokens 是否随时长线性增长？这决定成本策略的根本方向。"""
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.video import mm  # noqa: E402

FF = r"C:\Users\文宇航\AppData\Local\ffmpeg\ffmpeg-8.1-essentials_build\bin\ffmpeg.exe"
SRC = Path("app/data/uploads/ec43de926b76/original.mp4")
TMP = Path(os.getenv("TEMP_DIR", tempfile.gettempdir()))
client = mm.get_client()

print("=" * 74)
print("video_tokens 随时长变化规律")
print("=" * 74)
print(f"{'时长':>8} {'文件大小':>10} {'video_tokens':>14} {'tokens/分钟':>12} {'耗时':>7}")
print("-" * 74)

for minutes in [1, 3, 6, 10, 19]:
    clip = TMP / f"dur_{minutes}min.mp4"
    if not clip.exists():
        subprocess.run(
            [FF, "-v", "error", "-y", "-t", str(minutes * 60), "-i", str(SRC),
             "-c", "copy", str(clip)],
            capture_output=True,
        )
    if not clip.exists():
        print(f"{minutes:>6}min  截取失败")
        continue

    sz = clip.stat().st_size / 1024 / 1024
    try:
        t = time.time()
        r = client.analyze(clip, "用一句话概括。")
        dt = time.time() - t
        vt = (r.usage or {}).get("input_tokens_details", {}).get("video_tokens", 0)
        per_min = vt / minutes if minutes else 0
        print(f"{minutes:>6}min {sz:>9.1f}M {vt:>14,} {per_min:>12,.0f} {dt:>6.1f}s")
    except Exception as exc:  # noqa: BLE001
        print(f"{minutes:>6}min  失败 {type(exc).__name__}: {str(exc)[:50]}")
