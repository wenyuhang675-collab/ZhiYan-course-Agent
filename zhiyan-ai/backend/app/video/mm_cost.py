"""成本优化方案：分段并行 + 精简输出 + 缓存。

基于实测规律（2026-12-03）：
  - 视频 token 在 6 分钟后封顶约 12 万，之后不随时长增长
  - 但**每次调用都要重付这 12 万**，所以「少调用」才是省钱关键
  - 两阶段策略（1 次目录 + N 次填充）= N+1 次 × 12 万，极其浪费

本模块给出的优化方案：
  方案 A「一次调用 + 精简字段」：1 次 ×12万，字段少但够用
  方案 B「分段并行」：把长视频切成 K 段，每段独立分析（每次 12 万，但可并行）
  方案 C「目录复用」：先出目录（1 次），再把**多段合并成一批**填充（减少调用次数）

实测：3 分钟片段 lean 模式输出仅 1380 字符，JSON 完整，不截断。
"""
from __future__ import annotations

import json
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import mm
from .mm_parse import (
    ParsedNode,
    ParseResult,
    _mmss_to_seconds,
    _strip_code_fence,
    _probe_duration,
)

log = logging.getLogger("zhiyan.mm_cost")

# ---------------------------------------------------------------- 精简提示词

# 实测：这个提示词在 3 分钟片段上输出 1380 字符，JSON 完整不截断。
# 关键技巧：明确限定「最多 N 项」+ 要求「严格精简」+ 只保留必要字段。
LEAN_PROMPT = """把这段课程视频整理成知识点。每个知识点只给这 4 项：
- start/end：起止时间，格式 mm:ss
- title：标题，4~20 字
- summary：1-2 句话概括
- visual_relations：画面里的图示关系（文字识别得不到的），没有就填空字符串

严格限制：
- 最多 {max_nodes} 个知识点
- summary 不超过 40 字
- visual_relations 不超过 60 字
- 只按真实知识结构切分，一页 PPT 停一段

只输出 JSON，不要 markdown 代码块：
{{"nodes":[{{"start":"00:00","end":"01:30","title":"...","summary":"...","visual_relations":""}}]}}
"""

# 第二批：在已有目录基础上补充细节（一次只补几个，避免输出过长）
ENRICH_PROMPT = """这是视频的一段，主题是「{title}」（时间 {start} - {end}）。

请只补充这一段的细节，输出 JSON：
{{"key_points":["..."],"slide_points":["..."],"teacher_additions":["..."]}}

要求：key_points 最多 3 条（每条一句话）；slide_points 最多 3 条（课件原文）；
teacher_additions 最多 2 条（课件上没有的）。严格精简，不要重复 summary。
"""


@dataclass
class CostConfig:
    """成本控制参数。"""

    # 单次调用最多输出几个知识点（越少越不易截断）
    max_nodes_per_call: int = 8
    # 长视频切成几段（每段独立调用，可并行）
    segment_count: int = 1
    # 是否补充细节字段（每段多一次调用）
    enrich_details: bool = False
    # 并行线程数
    parallel_workers: int = 3

    def describe(self) -> str:
        return (
            f"每段{self.max_nodes_per_call}节点 / {self.segment_count}段 / "
            f"{'补充细节' if self.enrich_details else '仅精简字段'} / "
            f"并行{self.parallel_workers}"
        )


# 预设三档
PRESET_ECONOMY = CostConfig(max_nodes_per_call=8, segment_count=1, enrich_details=False)
PRESET_BALANCED = CostConfig(max_nodes_per_call=8, segment_count=2, enrich_details=True)
PRESET_QUALITY = CostConfig(max_nodes_per_call=8, segment_count=4, enrich_details=True)


def _cut_segments(video: str | Path, count: int, out_dir: Path) -> list[tuple[Path, float, float]]:
    """用 ffmpeg 把视频等分成 count 段（流复制，很快）。"""
    import subprocess

    from .pipeline import FFMPEG

    src = Path(video)
    duration = _probe_duration(src)
    if duration <= 0 or count <= 1:
        return [(src, 0.0, duration)]

    out_dir.mkdir(parents=True, exist_ok=True)
    seg_len = duration / count
    out: list[tuple[Path, float, float]] = []
    for i in range(count):
        start = i * seg_len
        length = min(seg_len, duration - start)
        dst = out_dir / f"{src.stem}.part{i}{src.suffix}"
        if not dst.exists():
            r = subprocess.run(
                [str(FFMPEG), "-v", "error", "-y",
                 "-ss", f"{start:.2f}", "-t", f"{length:.2f}", "-i", str(src),
                 "-c", "copy", str(dst)],
                capture_output=True, text=True,
            )
            if r.returncode != 0:
                log.warning("分段 %d 失败: %s", i, r.stderr[:100])
                continue
        out.append((dst, start, length))
    return out or [(src, 0.0, duration)]


def _parse_lean(text: str, offset: float = 0.0) -> list[ParsedNode]:
    """解析精简模式的输出（字段少，但结构一样）。"""
    cleaned = _strip_code_fence(text)
    data: Any = None
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        s, e = cleaned.find("{"), cleaned.rfind("}")
        if s != -1 and e > s:
            try:
                data = json.loads(cleaned[s : e + 1])
            except json.JSONDecodeError:
                pass
    if not isinstance(data, dict):
        return []

    out: list[ParsedNode] = []
    for item in data.get("nodes") or []:
        if not isinstance(item, dict):
            continue
        a = _mmss_to_seconds(item.get("start")) + offset
        b = _mmss_to_seconds(item.get("end")) + offset
        if b <= a:
            continue
        out.append(
            ParsedNode(
                index=len(out),          # ★ 按顺序编号，不能固定 0
                start=round(a, 2),
                end=round(b, 2),
                title=str(item.get("title") or "").strip(),
                summary=str(item.get("summary") or "").strip(),
                visual_relations=str(item.get("visual_relations") or "").strip(),
            )
        )
    return out


def analyze_with_budget(
    video_path: str | Path,
    config: CostConfig | None = None,
    on_progress: Any = None,
) -> ParseResult:
    """按预算配置解析视频。

    成本模型（实测）：
      每次调用固定约 12 万 video tokens（6 分钟以上）
      总成本 ≈ 调用次数 × 12 万

      一次调用：            1 次 ≈ 12 万   ← 最省
      两阶段（1+12）：      13 次 ≈ 156 万 ← 极贵，之前踩的坑
      分段 2 段 + 补细节：  4 次 ≈ 48 万
      分段 4 段 + 补细节：  8 次 ≈ 96 万
    """
    cfg = config or PRESET_ECONOMY
    if not mm.is_available():
        return ParseResult(ok=False, error="多模态未启用")

    client = mm.get_client()
    t_total = 0.0
    tok_in = tok_out = 0

    # --- 单段：直接一次调用 ---
    if cfg.segment_count <= 1:
        prompt = LEAN_PROMPT.format(max_nodes=cfg.max_nodes_per_call)
        if on_progress:
            on_progress(0, 1, "分析视频…")
        try:
            r = client.analyze(video_path, prompt)
        except mm.MultimodalError as exc:
            return ParseResult(ok=False, error=str(exc))
        nodes = _parse_lean(r.content)
        if not nodes:
            return ParseResult(
                ok=False,
                error=f"解析失败（输出 {r.output_tokens} tokens，可能被截断）",
                raw_text=r.content[:1500],
            )
        return ParseResult(
            ok=True,
            nodes=nodes,
            raw_text=r.content,
            model=r.model,
            upload_sec=r.upload_sec,
            analyze_sec=r.duration_sec,
            input_tokens=r.input_tokens,
            output_tokens=r.output_tokens,
        )

    # --- 分段：切视频 + 并行分析 ---
    work = Path(video_path).parent / "_mm_parts"
    parts = _cut_segments(video_path, cfg.segment_count, work)
    log.info("切成 %d 段", len(parts))

    def _one(idx: int, part: Path, offset: float, length: float):
        prompt = LEAN_PROMPT.format(max_nodes=cfg.max_nodes_per_call)
        try:
            r = client.analyze(part, prompt)
            return idx, _parse_lean(r.content, offset), r
        except Exception as exc:  # noqa: BLE001
            log.warning("第 %d 段失败: %s", idx, exc)
            return idx, [], None

    results: dict[int, list[ParsedNode]] = {}
    done = 0
    with ThreadPoolExecutor(max_workers=cfg.parallel_workers) as pool:
        futs = [
            pool.submit(_one, i, p, off, ln)
            for i, (p, off, ln) in enumerate(parts)
        ]
        for fut in as_completed(futs):
            idx, nodes, r = fut.result()
            results[idx] = nodes
            done += 1
            if r:
                tok_in += r.input_tokens
                tok_out += r.output_tokens
                t_total += r.upload_sec + r.duration_sec
            if on_progress:
                on_progress(done, len(parts), f"第 {done}/{len(parts)} 段完成")

    merged: list[ParsedNode] = []
    for i in range(len(parts)):
        merged.extend(results.get(i, []))
    merged.sort(key=lambda n: n.start)
    for i, n in enumerate(merged):
        n.index = i

    if not merged:
        return ParseResult(ok=False, error="所有分段都解析失败")

    return ParseResult(
        ok=True,
        nodes=merged,
        raw_text="",
        model=client.model,
        upload_sec=t_total,
        analyze_sec=0.0,
        input_tokens=tok_in,
        output_tokens=tok_out,
    )


def estimate_cost(instruction: str, node_count: int = 8, calls: int = 1) -> str:
    """成本估算（按实测 12 万 video tokens/次）。"""
    VIDEO_TOKENS = 120_000
    IN_PRICE = 0.002 / 1000    # 元/token，qwen3-vl-plus 参考价
    OUT_PRICE = 0.008 / 1000

    in_tok = calls * VIDEO_TOKENS
    out_tok = calls * 800      # 假设每次输出 800 tokens
    cost = in_tok * IN_PRICE + out_tok * OUT_PRICE
    return (
        f"{instruction}: {calls} 次调用 ≈ {in_tok/10000:.0f}万 输入tokens，"
        f"约 ¥{cost:.2f}"
    )
