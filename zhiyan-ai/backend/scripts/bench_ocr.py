"""OCR 性能对比：原图 vs 缩放，mkldnn 开 vs 关。

用来决定渲染管线的 OCR 参数。
"""
from __future__ import annotations

import glob
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ROOT = Path(r"D:\rag\Zhiyan-Agent\backend\app\data\models")
os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(ROOT / "paddlex"))
os.environ.setdefault("MODELSCOPE_CACHE", str(ROOT / "modelscope"))

from PIL import Image  # noqa: E402
from paddleocr import PaddleOCR  # noqa: E402

FRAMES = sorted(glob.glob(r"D:\rag\Zhiyan-Agent\backend\video_out\frames\samples\node_00*_s*.png"))[:3]
SCALED_DIR = Path(r"D:\rag\Zhiyan-Agent\backend\_ocr_bench")
SCALED_DIR.mkdir(parents=True, exist_ok=True)


def prepare(scale: float) -> list[Path]:
    out = []
    for f in FRAMES:
        src = Path(f)
        dst = SCALED_DIR / f"x{scale}_{src.name}"
        if not dst.exists():
            im = Image.open(src)
            im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS).save(dst)
        out.append(dst)
    return out


def bench(ocr: PaddleOCR, paths: list[Path], label: str) -> None:
    # 预热一帧，排除首次推理的初始化开销
    list(ocr.predict(str(paths[0])))
    t = time.perf_counter()
    total_lines = 0
    for p in paths:
        res = list(ocr.predict(str(p)))
        if res:
            total_lines += len(res[0].get("rec_texts") or [])
    dt = time.perf_counter() - t
    print(f"{label:<28} 用时 {dt:6.1f}s  单帧 {dt/len(paths):5.1f}s  共 {total_lines} 行")


def main() -> int:
    if not FRAMES:
        print("找不到测试帧")
        return 1
    print(f"原始尺寸: {Image.open(FRAMES[0]).size}")
    print(f"测试帧数: {len(FRAMES)}\n")

    # 方案 A：禁用 mkldnn（当前实现）
    ocr_a = PaddleOCR(
        lang="ch", device="cpu", enable_mkldnn=False,
        use_doc_orientation_classify=False, use_doc_unwarping=False,
        use_textline_orientation=False,
    )
    orig = prepare(1.0)
    bench(ocr_a, orig, "A 原图 + mkldnn关")

    scaled = prepare(0.6)
    bench(ocr_a, scaled, "B 0.6x缩放 + mkldnn关")

    return 0


if __name__ == "__main__":
    sys.exit(main())
