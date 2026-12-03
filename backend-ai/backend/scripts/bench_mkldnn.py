"""测试 mkldnn（oneDNN）能否安全启用 —— 它通常能让 CPU 推理快数倍。

之前 enable_mkldnn=True 时报：
    NotImplementedError: ConvertPirAttribute2RuntimeAttribute not support
怀疑与 Paddle 3.x 的新 IR 有关，尝试 FLAGS_enable_pir_api=0 规避。
必须在 import paddle 之前设置环境变量。
"""
from __future__ import annotations

import glob
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "app" / "data" / "models"
os.environ["PADDLE_PDX_CACHE_HOME"] = str(ROOT / "paddlex")
os.environ["MODELSCOPE_CACHE"] = str(ROOT / "modelscope")
# 关键：尝试关闭 PIR 新执行器
os.environ["FLAGS_enable_pir_api"] = "0"
os.environ["FLAGS_use_mkldnn"] = "1"

from paddleocr import PaddleOCR  # noqa: E402

FRAMES = sorted(glob.glob(str(Path(__file__).resolve().parent.parent / "_ocr_bench" / "x0.6_*.png")))[:3]


def main() -> int:
    if not FRAMES:
        print("找不到缩放测试帧，请先跑 bench_ocr.py")
        return 1
    print(f"帧数: {len(FRAMES)}")
    try:
        ocr = PaddleOCR(
            lang="ch", device="cpu",
            enable_mkldnn=True,
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )
        list(ocr.predict(FRAMES[0]))  # 预热
        t = time.perf_counter()
        lines = 0
        for f in FRAMES:
            res = list(ocr.predict(f))
            if res:
                lines += len(res[0].get("rec_texts") or [])
        dt = time.perf_counter() - t
        print(f"RESULT mkldnn开 用时 {dt:.1f}s 单帧 {dt/len(FRAMES):.1f}s 行数={lines}")
    except Exception as exc:  # noqa: BLE001
        print(f"RESULT mkldnn开 失败: {type(exc).__name__}: {str(exc)[:160]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
