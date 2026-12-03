"""RapidOCR(ONNXRuntime) vs PaddleOCR 的速度与准确率对比。

RapidOCR 用的是同一套 PP-OCR 模型，但走 ONNXRuntime CPU 推理，
通常比 Paddle 原生 CPU 快数倍（尤其在 mkldnn 不可用时）。
"""
from __future__ import annotations

import glob
import sys
import time
from pathlib import Path

FRAMES_ORIG = sorted(glob.glob(str(Path(__file__).resolve().parent.parent / "_ocr_bench" / "x1.0_*.png")))[:3]
FRAMES_SCALED = sorted(glob.glob(str(Path(__file__).resolve().parent.parent / "_ocr_bench" / "x0.6_*.png")))[:3]


def bench(frames: list[str], label: str) -> list[str]:
    """跑 RapidOCR，返回首帧识别文本用于比对。"""
    from rapidocr_onnxruntime import RapidOCR

    engine = RapidOCR()
    engine(frames[0])  # 预热
    t = time.perf_counter()
    lines_total = 0
    first_texts: list[str] = []
    for i, f in enumerate(frames):
        result, _ = engine(f)
        texts = [r[1] for r in (result or [])]
        lines_total += len(texts)
        if i == 0:
            first_texts = texts
    dt = time.perf_counter() - t
    print(f"{label:<26} 用时 {dt:6.1f}s  单帧 {dt/len(frames):5.1f}s  共 {lines_total} 行")
    return first_texts


def main() -> int:
    if not FRAMES_ORIG or not FRAMES_SCALED:
        print("缺少测试帧")
        return 1
    print(f"原图帧: {len(FRAMES_ORIG)}  缩放帧: {len(FRAMES_SCALED)}\n")

    t1 = bench(FRAMES_ORIG, "RapidOCR 原图")
    t2 = bench(FRAMES_SCALED, "RapidOCR 0.6x缩放")

    print("\n--- 识别内容抽样（原图首帧）---")
    for x in t1[:10]:
        print("   ", x[:60])
    print(f"\n原图与缩放行数对比: {len(t1)} vs {len(t2)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
