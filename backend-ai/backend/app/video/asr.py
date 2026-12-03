"""语音转写（FunASR Paraformer，中文场景效果优于 Whisper）。

产出带时间戳的字幕流，用于和 PPT 画面在节点级别对齐。

关于分段转写：
  FunASR 一次性处理整段音频，中间没有任何回调 —— 17 分钟视频要跑约 5 分钟，
  期间进度条会**停在 50% 不动**，用户以为卡死了。
  这里按固定时长切段、逐段转写并回调进度，让上层能持续更新 UI。
"""
from __future__ import annotations

import os
import subprocess
import threading
from pathlib import Path
from typing import Callable

# ModelScope 的默认缓存目录在部分 Windows 环境下会因权限组合问题创建失败
# （WinError 5 拒绝访问），统一重定向到工作区内。
_CACHE_ROOT = Path(__file__).resolve().parents[1] / "data" / "models"
os.environ.setdefault("MODELSCOPE_CACHE", str(_CACHE_ROOT / "modelscope"))
os.environ.setdefault("HF_HOME", str(_CACHE_ROOT / "huggingface"))

FFMPEG_DIR = Path(r"C:\Users\文宇航\AppData\Local\ffmpeg\ffmpeg-8.1-essentials_build\bin")
FFMPEG = FFMPEG_DIR / "ffmpeg.exe"

# 每段时长（秒）。太长则进度更新间隔大，太短则模型重复加载开销大。
SEGMENT_SECONDS = 180

_asr = None
_lock = threading.Lock()


def get_asr():
    """懒加载 FunASR 模型（首次会下载模型）。"""
    global _asr
    if _asr is None:
        with _lock:
            if _asr is None:
                from funasr import AutoModel

                _asr = AutoModel(
                    model="paraformer-zh",
                    vad_model="fsmn-vad",
                    punc_model="ct-punc",
                    disable_update=True,
                )
    return _asr


def _parse_result(res: list) -> list[dict]:
    """把 FunASR 输出解析成 [{start, end, text}]。"""
    sentences: list[dict] = []
    for item in res or []:
        stamps = item.get("sentence_info") or item.get("timestamp") or []
        text = str(item.get("text", "")).strip()
        if not text:
            continue

        if item.get("sentence_info"):
            for s in item["sentence_info"]:
                st = float(s.get("start", 0)) / 1000.0
                en = float(s.get("end", 0)) / 1000.0
                txt = str(s.get("text", "")).strip()
                if txt:
                    sentences.append({"start": round(st, 2), "end": round(en, 2), "text": txt})
        else:
            st = float(stamps[0]) / 1000.0 if stamps else 0.0
            en = float(stamps[-1]) / 1000.0 if stamps else st
            sentences.append({"start": round(st, 2), "end": round(en, 2), "text": text})
    return sentences


def probe_duration(audio_path: str | Path) -> float:
    """读取音频时长（秒）。用于决定切几段。"""
    if not FFMPEG.exists():
        return 0.0
    ffprobe = FFMPEG_DIR / "ffprobe.exe"
    out = subprocess.run(
        [str(ffprobe), "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 0.0


def _slice_audio(audio_path: Path, start: float, duration: float, target: Path) -> bool:
    """用 ffmpeg 切出一段音频。"""
    cmd = [
        str(FFMPEG), "-v", "error", "-y",
        "-ss", str(start), "-t", str(duration),
        "-i", str(audio_path),
        "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
        str(target),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode == 0 and target.exists()


def transcribe(
    audio_path: str | Path,
    on_progress: Callable[[float, str], None] | None = None,
    segment_seconds: int = SEGMENT_SECONDS,
) -> list[dict]:
    """转写音频，返回 [{start, end, text}]。

    Args:
        audio_path: 16kHz 单声道 wav
        on_progress: 进度回调 (fraction 0-1, message)，用于长视频持续反馈
        segment_seconds: 分段时长，0 表示不分段（一次性处理）
    """
    audio = Path(audio_path)
    model = get_asr()

    # 短音频或明确要求不分段 → 一次性处理
    duration = probe_duration(audio)
    if segment_seconds <= 0 or duration <= 0 or duration <= segment_seconds * 1.5:
        if on_progress:
            on_progress(0.0, f"转写整段音频（{duration:.0f}s）")
        res = model.generate(input=str(audio), batch_size_s=300, sentence_timestamp=True)
        if on_progress:
            on_progress(1.0, "转写完成")
        return _parse_result(res)

    # 长音频 → 分段处理，每段完成回调一次进度
    total_segments = int(duration // segment_seconds) + (1 if duration % segment_seconds else 0)
    sentences: list[dict] = []
    tmp_dir = audio.parent / "_asr_segments"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    for i in range(total_segments):
        seg_start = i * segment_seconds
        seg_dur = min(segment_seconds, duration - seg_start)
        if seg_dur <= 1:
            continue

        seg_path = tmp_dir / f"seg_{i:03d}.wav"
        # 前后各留 0.3s 重叠，避免在词中间切断导致首尾丢字
        overlap = 0.3 if i > 0 else 0.0
        if not _slice_audio(audio, max(0.0, seg_start - overlap), seg_dur + overlap, seg_path):
            if on_progress:
                on_progress((i + 1) / total_segments, f"第 {i + 1}/{total_segments} 段切片失败，跳过")
            continue

        # 单段 CPU 转写约 3 分钟，期间没有任何回调 —— 先在**开始前**报一次进度，
        # 否则前端会有 3 分钟停在同一个百分比，看起来像卡死。
        if on_progress:
            on_progress(
                i / total_segments,
                f"正在转写第 {i + 1}/{total_segments} 段（{int(seg_dur)}s，约需 3 分钟）",
            )

        res = model.generate(input=str(seg_path), batch_size_s=300, sentence_timestamp=True)
        for s in _parse_result(res):
            # 时间戳要加回段偏移
            s["start"] = round(s["start"] + seg_start - overlap, 2)
            s["end"] = round(s["end"] + seg_start - overlap, 2)
            sentences.append(s)
        seg_path.unlink(missing_ok=True)

        if on_progress:
            pct = (i + 1) / total_segments
            elapsed = int(seg_dur)
            on_progress(pct, f"转写第 {i + 1}/{total_segments} 段（{elapsed}s）")

    # 清理临时目录
    try:
        tmp_dir.rmdir()
    except OSError:
        pass

    # 按时间排序 + 去重（重叠区可能产生重复句）
    sentences.sort(key=lambda s: s["start"])
    deduped: list[dict] = []
    seen_texts: set[tuple[int, str]] = set()
    for s in sentences:
        key = (int(s["start"] // 2), s["text"])
        if key in seen_texts:
            continue
        seen_texts.add(key)
        deduped.append(s)
    return deduped


def narration_for_range(sentences: list[dict], start: float, end: float) -> str:
    """取出落在 [start, end) 区间内的讲解内容。"""
    picked = [s for s in sentences if s["end"] > start and s["start"] < end]
    return "\n".join(s["text"] for s in picked)
