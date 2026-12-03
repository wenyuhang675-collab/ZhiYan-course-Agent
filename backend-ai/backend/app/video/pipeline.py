"""视频解析管线：把课程视频拆成「知识点节点」。

三个阶段：
  1. scene_detect —— ffmpeg 场景切换检测，得到知识点边界时间轴
  2. extract_frames —— 每个区间抽一帧（取中点，避开转场）
  3. transcribe —— 音频转写，得到带时间戳的字幕流

设计要点：场景切换点就是天然的知识点边界。实测 17 分钟视频检出 16 个
切换点，与该视频的 16 页 PPT 完全吻合。
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, asdict
from pathlib import Path

# ffmpeg 真实路径（WinGet 的符号链接是坏的）
FFMPEG_DIR = Path(r"C:\Users\文宇航\AppData\Local\ffmpeg\ffmpeg-8.1-essentials_build\bin")
FFMPEG = FFMPEG_DIR / "ffmpeg.exe"
FFPROBE = FFMPEG_DIR / "ffprobe.exe"

# 场景检测阈值：实测 0.1 会漏页（只检出 7 个），0.02 会把一页切碎（224 个）
# 0.05 对这批 PPT 课程视频最合适
SCENE_THRESHOLD = 0.05


@dataclass
class Node:
    """一个知识点节点。"""

    index: int
    start: float
    end: float
    frame_path: str = ""
    slide_text: str = ""
    narration: str = ""

    @property
    def duration(self) -> float:
        return round(self.end - self.start, 2)


def ensure_ffmpeg() -> None:
    if not FFMPEG.exists():
        found = shutil.which("ffmpeg")
        if not found:
            raise RuntimeError(
                f"找不到 ffmpeg：{FFMPEG} 不存在，且 PATH 中也没有。"
                f"请把 {FFMPEG_DIR} 加入 PATH。"
            )


def probe_duration(video: str | Path) -> float:
    """读取视频时长（秒）。"""
    ensure_ffmpeg()
    out = subprocess.run(
        [
            str(FFPROBE), "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(video),
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if out.returncode != 0:
        raise RuntimeError(f"ffprobe 失败：{out.stderr[:300]}")
    return float(out.stdout.strip())


def scene_detect(video: str | Path, threshold: float = SCENE_THRESHOLD) -> list[float]:
    """检测场景切换时间点，返回升序列表（不含 0）。"""
    ensure_ffmpeg()
    cmd = [
        str(FFMPEG), "-v", "error", "-i", str(video),
        "-vf", f"select='gt(scene,{threshold})',metadata=print:file=-",
        "-f", "null", "-",
    ]
    out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    pts: list[float] = []
    for m in re.finditer(r"pts_time:([0-9.]+)", out.stdout):
        t = float(m.group(1))
        if t > 0.5:  # 忽略片头
            pts.append(t)
    return sorted(set(round(t, 2) for t in pts))


def build_nodes(
    video: str | Path,
    threshold: float = SCENE_THRESHOLD,
    min_duration: float = 3.0,
) -> list[Node]:
    """把视频切成节点区间。"""
    duration = probe_duration(video)
    cuts = scene_detect(video, threshold)

    bounds = [0.0, *cuts, duration]
    nodes: list[Node] = []
    for i in range(len(bounds) - 1):
        start, end = bounds[i], bounds[i + 1]
        if end - start < min_duration:
            # 过短的区间并入前一个节点
            if nodes:
                nodes[-1].end = end
            continue
        nodes.append(Node(index=len(nodes), start=round(start, 2), end=round(end, 2)))

    # 末尾兜底：最后一个节点延伸至视频结束
    if nodes:
        nodes[-1].end = duration
    return nodes


def extract_frames(video: str | Path, nodes: list[Node], out_dir: str | Path) -> list[Node]:
    """为每个节点抽取一帧（取区间中点，避开转场画面）。"""
    ensure_ffmpeg()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for node in nodes:
        mid = round((node.start + node.end) / 2, 2)
        target = out / f"node_{node.index:03d}_{int(mid):05d}.png"
        if target.exists():
            node.frame_path = str(target)
            continue
        cmd = [
            str(FFMPEG), "-v", "error", "-y",
            "-ss", str(mid), "-i", str(video),
            "-frames:v", "1", "-q:v", "2",
            str(target),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0 or not target.exists():
            print(f"    ⚠ 节点 {node.index} 抽帧失败：{r.stderr[:120]}", file=sys.stderr)
            continue
        node.frame_path = str(target)
    return nodes


def extract_audio(video: str | Path, out_wav: str | Path) -> Path:
    """抽取 16kHz 单声道 WAV（ASR 标准输入）。"""
    ensure_ffmpeg()
    out = Path(out_wav)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(FFMPEG), "-v", "error", "-y",
        "-i", str(video), "-vn",
        "-ac", "1", "-ar", "16000",
        "-c:a", "pcm_s16le",
        str(out),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"音频抽取失败：{r.stderr[:300]}")
    return out


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="视频 → 知识点节点")
    parser.add_argument("video", help="视频文件路径")
    parser.add_argument("--out", default="./pipeline_out", help="输出目录")
    parser.add_argument("--threshold", type=float, default=SCENE_THRESHOLD)
    parser.add_argument("--no-frames", action="store_true", help="跳过抽帧")
    args = parser.parse_args()

    print(f"视频: {args.video}")
    duration = probe_duration(args.video)
    print(f"时长: {duration:.1f}s ({duration/60:.1f} 分钟)")

    print(f"\n[1/3] 场景检测（阈值 {args.threshold}）…")
    nodes = build_nodes(args.video, args.threshold)
    print(f"      检出 {len(nodes)} 个知识点区间")
    for n in nodes[:5]:
        print(f"      #{n.index} {n.start:>7.1f}s → {n.end:>7.1f}s  ({n.duration:>5.1f}s)")
    if len(nodes) > 5:
        print(f"      … 其余 {len(nodes)-5} 个")

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    if not args.no_frames:
        print("\n[2/3] 抽帧…")
        nodes = extract_frames(args.video, nodes, out_dir / "frames")
        print(f"      完成，成功 {sum(1 for n in nodes if n.frame_path)} 帧")

    print("\n[3/3] 抽取音频…")
    wav = extract_audio(args.video, out_dir / "audio.wav")
    print(f"      {wav}  ({wav.stat().st_size/1024/1024:.1f} MB)")

    timeline = out_dir / "timeline.json"
    timeline.write_text(
        json.dumps([asdict(n) for n in nodes], ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    print(f"\n时间轴已保存：{timeline}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
