"""在内容密集的帧上对比 PaddleOCR 与 RapidOCR 的识别质量。"""
from __future__ import annotations

import glob
import os
import sys
from pathlib import Path

ROOT = Path(r"D:\rag\Zhiyan-Agent\backend\app\data\models")
os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(ROOT / "paddlex"))
os.environ.setdefault("MODELSCOPE_CACHE", str(ROOT / "modelscope"))

# 选内容最密集的一帧（node_005 区间，PPT 文字多）
CANDIDATES = sorted(glob.glob(r"D:\rag\Zhiyan-Agent\backend\video_out\frames\samples\node_005_s*.png"))
TARGET = CANDIDATES[2] if len(CANDIDATES) > 2 else CANDIDATES[0]


def main() -> int:
    print(f"测试帧: {Path(TARGET).name}\n")

    print("=== RapidOCR ===")
    from rapidocr_onnxruntime import RapidOCR

    rr = RapidOCR()
    result, _ = rr(TARGET)
    rapid_lines = [r[1] for r in (result or [])]
    for x in rapid_lines:
        print("  ", x[:70])

    print(f"\n=== PaddleOCR ===")
    from paddleocr import PaddleOCR

    po = PaddleOCR(
        lang="ch", device="cpu", enable_mkldnn=False,
        use_doc_orientation_classify=False, use_doc_unwarping=False,
        use_textline_orientation=False,
    )
    res = list(po.predict(TARGET))
    paddle_lines = list(res[0].get("rec_texts") or []) if res else []
    for x in paddle_lines:
        print("  ", str(x)[:70])

    print(f"\n行数：RapidOCR={len(rapid_lines)}  PaddleOCR={len(paddle_lines)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
