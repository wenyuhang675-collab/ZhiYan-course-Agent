"""PPT 画面文字提取。

PPT 画面是白底深色的清晰印刷体，OCR 准确率远高于 ASR，
能精确拿到「互斥条件」「不剥夺条件」这类术语。

引擎选择（实测对比，见 scripts/compare_ocr.py）：
  - RapidOCR(ONNXRuntime)：单帧 2.2s，识别质量与 PaddleOCR 一致 → **主引擎**
  - PaddleOCR：单帧 23.7s（Paddle 3.3.1 的 mkldnn 有 bug 只能关掉，导致极慢）→ 备用

两者用的是同一套 PP-OCR 模型，所以精度相同、速度差 11 倍。
"""
from __future__ import annotations

import os
import re
import threading
from pathlib import Path

# PaddleX / PaddlePaddle 默认要在 %USERPROFILE% 下建缓存目录，在部分 Windows
# 环境下会因权限问题失败（WinError 3/5），统一重定向到工作区内。
# 注意变量名：PADDLE_PDX_CACHE_HOME（不是 PADDLEX_HOME）。
_CACHE_ROOT = Path(__file__).resolve().parents[1] / "data" / "models"
os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(_CACHE_ROOT / "paddlex"))
os.environ.setdefault("PADDLE_HOME", str(_CACHE_ROOT / "paddle"))
os.environ.setdefault("MODELSCOPE_CACHE", str(_CACHE_ROOT / "modelscope"))
os.environ.setdefault("HF_HOME", str(_CACHE_ROOT / "huggingface"))

_engine = None
_engine_name = ""
_lock = threading.Lock()

# 画面里常见的非知识点噪声（水印、推广信息），识别后过滤
_NOISE_PATTERNS = [
    r"后续更新关注公众号",
    r"永久联系微信",
    r"王道考研",
    r"CSKAOYAN\.COM",
    r"王道计算机教育",
    r"bilibili|bibi|bilbil|bib课堂|Lb课堂|bb课堂",
    r"^\s*\d+\s*$",
]


def _is_noise(line: str) -> bool:
    for pat in _NOISE_PATTERNS:
        if re.search(pat, line, re.IGNORECASE):
            return True
    return False


def get_engine():
    """懒加载 OCR 引擎，优先 RapidOCR，失败则回退 PaddleOCR。"""
    global _engine, _engine_name
    if _engine is None:
        with _lock:
            if _engine is None:
                try:
                    from rapidocr_onnxruntime import RapidOCR

                    _engine = RapidOCR()
                    _engine_name = "rapidocr"
                except Exception:  # noqa: BLE001 - 回退到 PaddleOCR
                    from paddleocr import PaddleOCR

                    # enable_mkldnn=False：规避 PaddlePaddle 3.x oneDNN 的
                    # "ConvertPirAttribute2RuntimeAttribute not support" 异常
                    _engine = PaddleOCR(
                        lang="ch",
                        device="cpu",
                        enable_mkldnn=False,
                        use_doc_orientation_classify=False,
                        use_doc_unwarping=False,
                        use_textline_orientation=False,
                    )
                    _engine_name = "paddleocr"
    return _engine


def engine_name() -> str:
    get_engine()
    return _engine_name


def _clean(lines: list[str]) -> tuple[list[str], list[float]]:
    kept: list[str] = []
    confs: list[float] = []
    for item in lines:
        text = str(item[0]).strip()
        if not text or _is_noise(text):
            continue
        kept.append(text)
        try:
            confs.append(float(item[1]))
        except (TypeError, ValueError):
            pass
    return kept, confs


def _run_rapid(engine, image_path: str | Path) -> list[tuple[str, float]]:
    result, _elapse = engine(str(image_path))
    out: list[tuple[str, float]] = []
    for row in result or []:
        # row: [box, text, score]
        try:
            out.append((str(row[1]), float(row[2])))
        except (IndexError, TypeError, ValueError):
            continue
    return out


def _run_paddle(engine, image_path: str | Path) -> list[tuple[str, float]]:
    out: list[tuple[str, float]] = []
    # PaddleOCR 3.x 必须走 predict()：ocr() 是旧接口，返回结构不同
    for res in engine.predict(str(image_path)):
        texts = res.get("rec_texts") or []
        scores = res.get("rec_scores") or []
        for i, t in enumerate(texts):
            score = 0.0
            if i < len(scores):
                try:
                    score = float(scores[i])
                except (TypeError, ValueError):
                    score = 0.0
            out.append((str(t), score))
    return out


def ocr_image(image_path: str | Path) -> dict:
    """识别单张图片，返回 {text, lines[], confidence, engine}。"""
    engine = get_engine()
    if _engine_name == "rapidocr":
        pairs = _run_rapid(engine, image_path)
    else:
        pairs = _run_paddle(engine, image_path)

    lines, confs = _clean(pairs)
    return {
        "text": "\n".join(lines),
        "lines": lines,
        "confidence": round(sum(confs) / len(confs), 4) if confs else 0.0,
        "engine": _engine_name,
    }


def ocr_frames(frame_paths: list[str | Path]) -> list[dict]:
    """批量识别，返回与输入同序的结果列表。"""
    return [ocr_image(p) for p in frame_paths]
