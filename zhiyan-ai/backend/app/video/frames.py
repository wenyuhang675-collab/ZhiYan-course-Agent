"""节点帧选取：同一页 PPT 可能被动画逐步揭示，需要挑内容最完整的一帧。

策略：幻灯片是白底深色文字，动画逐步显示内容 → **深色像素越多，内容越完整**。
因此用「墨迹量」（深色像素占比）作为打分，取最大值对应的帧。
相比「与首帧的差异度」，墨迹量既更贴合语义，又能用 numpy 向量化，
96 张图的评分从分钟级降到毫秒级。

性能说明（重要）：
  早期实现是「每个采样点起一次 ffmpeg 进程」，17 分钟视频 8 个节点 × 6 帧 = 48 次，
  尚可接受；但遇到 30+ 节点的视频就是 180+ 次进程启动，单是这个环节要 10 分钟以上。
  现在改为：**整段视频一次性抽帧到帧池**（1 次 ffmpeg 调用），
  各节点从池里按时间就近取帧。进程启动次数从 N×6 降到 1。
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from .pipeline import FFMPEG, Node, ensure_ffmpeg, probe_duration

# 采样帧统一缩到这个尺寸再打分，够用又快
_THUMB = (320, 180)
# 深色像素阈值（0-255），低于此值算「有内容」
_INK_THRESHOLD = 140

# 帧池采样间隔（秒）。越小越准但磁盘/解码开销越大。
# 2 秒对「每页停留 30-160 秒」的课件足够密。
POOL_INTERVAL = 2.0
# 帧池宽度（等比缩放）。OCR 需要能看清文字，1280 对 1080p 课件足够。
POOL_WIDTH = 1280
# 每节点采样帧数
SAMPLES_PER_NODE = 6


def _pool_dir(work_dir: Path) -> Path:
    return work_dir / "pool"


def build_frame_pool(video: str | Path, work_dir: Path, interval: float = POOL_INTERVAL) -> None:
    """一次性把整段视频按固定间隔抽成帧池（单次 ffmpeg 调用）。

    已有帧池则跳过（支持 --resume 式的重跑）。
    """
    ensure_ffmpeg()
    pool = _pool_dir(work_dir)
    if pool.exists() and any(pool.glob("*.png")):
        return
    pool.mkdir(parents=True, exist_ok=True)

    cmd = [
        str(FFMPEG), "-v", "error", "-y",
        "-i", str(video),
        "-vf", f"fps=1/{interval},scale={POOL_WIDTH}:-1",
        "-q:v", "3",
        str(pool / "f_%05d.png"),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"帧池抽取失败: {r.stderr[:300]}")


def _pool_frames(work_dir: Path) -> list[tuple[float, Path]]:
    """返回帧池的 (时间戳, 路径) 列表。fps 滤镜下第 n 帧 ≈ n*interval 秒。"""
    pool = _pool_dir(work_dir)
    if not pool.exists():
        return []
    out: list[tuple[float, Path]] = []
    for p in sorted(pool.glob("*.png")):
        idx = int(p.stem.split("_")[-1])  # f_00001 -> 1
        # fps 滤镜输出第 1 帧对应 t=0（第一帧立即输出）
        t = (idx - 1) * POOL_INTERVAL
        out.append((t, p))
    return out


def sample_frames(
    video: str | Path,
    node: Node,
    out_dir: Path,
    samples: int = SAMPLES_PER_NODE,
) -> list[Path]:
    """在节点区间内均匀采样若干帧（从帧池就近取，不再每次起 ffmpeg）。

    参数 out_dir 保留仅为兼容旧调用；帧直接从池里读，不复制。
    """
    work_root = Path(out_dir).parent
    frames = _pool_frames(work_root)
    if not frames:
        # 没有池（异常情况）→ 兜底逐帧抽取
        return _sample_frames_fallback(video, node, out_dir, samples)

    span = max(node.end - node.start, 0.1)
    picked: list[Path] = []
    used: set[Path] = set()
    for i in range(samples):
        # 区间 15%~92% 之间均匀取，避开转场与片尾
        ratio = 0.15 + 0.77 * (i / max(samples - 1, 1))
        target_t = node.start + span * ratio
        # 找时间上最近的池帧
        best = min(frames, key=lambda f: abs(f[0] - target_t))
        if best[1] in used:
            continue
        used.add(best[1])
        picked.append(best[1])
    return picked


def _sample_frames_fallback(
    video: str | Path, node: Node, out_dir: Path, samples: int
) -> list[Path]:
    """兜底：逐帧抽取（仅在帧池不可用时使用）。"""
    ensure_ffmpeg()
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    span = max(node.end - node.start, 0.1)
    for i in range(samples):
        ratio = 0.15 + 0.77 * (i / max(samples - 1, 1))
        t = round(node.start + span * ratio, 2)
        target = out_dir / f"node_{node.index:03d}_s{i}_{int(t):05d}.png"
        if not target.exists():
            cmd = [
                str(FFMPEG), "-v", "error", "-y",
                "-ss", str(t), "-i", str(video),
                "-frames:v", "1", "-q:v", "2",
                str(target),
            ]
            r = subprocess.run(
                cmd, capture_output=True, text=True, encoding="utf-8", errors="replace"
            )
            if r.returncode != 0 or not target.exists():
                continue
        paths.append(target)
    return paths


def ink_score(image_path: str | Path) -> float:
    """墨迹量：深色像素占比。内容揭示得越完整，该值越大。"""
    try:
        with Image.open(image_path) as im:
            arr = np.asarray(im.convert("L").resize(_THUMB), dtype=np.uint8)
    except Exception:  # noqa: BLE001 - 读图失败不该中断管线
        return 0.0
    return float((arr < _INK_THRESHOLD).sum()) / arr.size


def pick_best_frame(video: str | Path, node: Node, work_dir: Path) -> Path | None:
    """为节点挑选内容最完整的一帧（墨迹量最大）。"""
    frames = sample_frames(video, node, work_dir / "samples")
    if not frames:
        return None
    scored = [(ink_score(f), f) for f in frames]
    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[0][1]


def refine_nodes(video: str | Path, nodes: list[Node], work_dir: Path) -> list[Node]:
    """为每个节点选定「最佳帧」，附加到 node.frame_path。

    先建帧池（1 次 ffmpeg），再逐节点从池中选帧 → 避免 N×6 次进程启动。
    """
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    # 提前一次性抽帧（失败不致命，后续走兜底）
    try:
        build_frame_pool(video, work_dir)
    except Exception:  # noqa: BLE001
        pass

    for i, node in enumerate(nodes):
        best = pick_best_frame(video, node, work_dir)
        if best is not None:
            node.frame_path = str(best)
        if (i + 1) % 10 == 0:
            # 进度可见性：长视频节点多时避免「卡住」的错觉
            print(f"[frames] 已完成 {i + 1}/{len(nodes)} 个节点的选帧", flush=True)
    return nodes


# ---------------------------------------------------------------- 标题带切分
#
# 为什么需要这套东西（踩过的坑）：
#   有些课件 PPT 页面里**嵌了视频播放**（Windows 任务管理器、Mac 活动监视器、QQ 登录动画）。
#   `select='gt(scene,0.05)'` 会被内嵌视频的画面变化反复触发，把一个知识点切成很多段；
#   而「墨迹量最大帧」选出来的又常常是内嵌视频的某一帧 —— 那一帧里根本没有幻灯片标题，
#   OCR 读到的「标题」于是变成视频窗口里的字（实测出现「活动监视器（所有进程）」这种）。
#
# 观察到的稳定信号：**幻灯片标题区（顶部居中大字）在整页停留期间不变**。
# 于是改用标题带图像差异做切分：纯 numpy，572 帧只要 1~2 秒，不需要逐帧 OCR。
#
# 实测（王道 012，19 分钟）：
#   标题带 diff 的 p50≈0.0002、p90≈0.002、跳页时 ≈0.25；
#   阈值 0.05 得到 7 个切点 → 8 个知识点，与该视频「知识总览」页的结构吻合。

# 标题带位置（按 768 高的参考分辨率给出，实际按比例换算）
TITLE_BAND = (20, 90)
# 标题带缩略尺寸（够比较即可，越小越快）
_TITLE_THUMB_W = 480
_TITLE_THUMB_H = 40
# 标题带差异阈值：>该值视为翻页。
# 实测（王道 012）：同页 diff 中位数 0.0002、p90 0.002；
# 跳页时约 0.25。取 0.08 可以在「内嵌视频窗口盖住标题带」时不被误触发。
TITLE_DIFF_THRESHOLD = 0.08
# 一个知识点至少多长（秒），更短的段并回前一段
TITLE_MIN_SEGMENT = 3.0


def _title_band(p: Path) -> np.ndarray:
    """取一帧的标题带灰度缩略图。"""
    with Image.open(p) as im:
        g = im.convert("L")
        w, h = g.size
        top = int(h * TITLE_BAND[0] / 768)
        bot = int(h * TITLE_BAND[1] / 768)
        crop = g.crop((0, top, w, bot)).resize((_TITLE_THUMB_W, _TITLE_THUMB_H))
    return np.asarray(crop, dtype=np.float32) / 255.0


def title_band_cuts(
    work_dir: Path,
    threshold: float = TITLE_DIFF_THRESHOLD,
    min_segment: float = TITLE_MIN_SEGMENT,
) -> list[float]:
    """用标题带图像差异给出知识点切点（升序，不含 0）。

    需要帧池已建好；池不存在时返回空列表（调用方回退到场景检测）。
    """
    frames = _pool_frames(Path(work_dir))
    if len(frames) < 4:
        return []

    sigs: list[np.ndarray] = []
    for _, p in frames:
        try:
            sigs.append(_title_band(p))
        except Exception:  # noqa: BLE001 - 坏帧跳过
            sigs.append(np.zeros((_TITLE_THUMB_H, _TITLE_THUMB_W), dtype=np.float32))

    cuts: list[float] = []
    for i in range(1, len(frames)):
        d = float(np.abs(sigs[i] - sigs[i - 1]).mean())
        if d > threshold:
            t = frames[i][0]
            # 与上一个切点太近的丢弃（同页抖动）
            if not cuts or t - cuts[-1] >= min_segment:
                cuts.append(round(t, 2))
    return cuts


def ink_band_ratio(p: Path) -> float:
    """标题带的深色像素占比，用来判断这一帧是否拍到了「幻灯片标题」。"""
    try:
        band = _title_band(p)
    except Exception:  # noqa: BLE001
        return 0.0
    return float((band < 0.45).mean())


def pick_rep_frame(work_dir: Path, start: float, end: float) -> Path | None:
    """在一个区间里挑「最可能拍到完整幻灯片」的帧。

    判据：标题带有适量文字墨迹（一行居中大字），既不是空白（片头/纯图页），
    也不是被内嵌视频窗口占满。多个合格候选时取最靠近区间中点的
    —— 中点离边界最远，最不容易是转场帧。
    """
    frames = _pool_frames(Path(work_dir))
    if not frames:
        return None
    inside = [(t, p) for t, p in frames if start < t < end]
    if not inside:
        inside = [(t, p) for t, p in frames if start <= t <= end]
    if not inside:
        return min(frames, key=lambda f: abs(f[0] - (start + end) / 2))[1]

    mid = (start + end) / 2
    plausible = [(t, p) for t, p in inside if 0.01 <= ink_band_ratio(p) <= 0.22]
    pool = plausible or inside
    return min(pool, key=lambda f: abs(f[0] - mid))[1]


def nodes_from_title_cuts(
    video: str | Path,
    work_dir: Path,
    threshold: float = TITLE_DIFF_THRESHOLD,
    min_segment: float = TITLE_MIN_SEGMENT,
) -> list[Node]:
    """用标题带切分构建节点时间轴（比场景检测更贴合「一页 PPT = 一个知识点」）。

    帧池不存在时先建；仍然拿不到切点则返回空列表，由调用方回退。
    """
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    if not _pool_frames(work_dir):
        try:
            build_frame_pool(video, work_dir)
        except Exception:  # noqa: BLE001
            return []

    cuts = title_band_cuts(work_dir, threshold, min_segment)
    if not cuts:
        return []

    duration = probe_duration(video)
    bounds = [0.0, *cuts, duration]
    nodes: list[Node] = []
    for i in range(len(bounds) - 1):
        start, end = bounds[i], bounds[i + 1]
        if end - start < min_segment:
            if nodes:
                nodes[-1].end = round(end, 2)
            continue
        nodes.append(Node(index=len(nodes), start=round(start, 2), end=round(end, 2)))
    if nodes:
        nodes[-1].end = duration
    # 每段挑代表性帧
    for n in nodes:
        rep = pick_rep_frame(work_dir, n.start, n.end)
        if rep is not None:
            n.frame_path = str(rep)
    return nodes
