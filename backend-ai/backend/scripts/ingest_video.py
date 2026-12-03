"""视频解析总入口：视频 → 节点级结构化内容。

用法：
    python scripts/ingest_video.py "<视频路径>" --out ./video_out
    python scripts/ingest_video.py "<视频路径>" --out ./video_out --resume   # 复用已缓存的 OCR/ASR
    python scripts/ingest_video.py "<视频路径>" --out ./video_out --no-asr   # 只测时间轴与 OCR

缓存：原始节点（含 PPT 文本与讲解）写入 raw_nodes.json。加 --resume 直接复用，
避免每次重跑都要等 ASR（17 分钟音频约 5 分钟）。
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.video.asr import narration_for_range, transcribe  # noqa: E402
from app.video.frames import nodes_from_title_cuts, refine_nodes  # noqa: E402
from app.video.fuse import (  # noqa: E402
    VideoNode,
    merge_similar_nodes,
    structure_nodes_async,
)
from app.video.ocr import engine_name, ocr_image  # noqa: E402
from app.video.pipeline import build_nodes, extract_audio  # noqa: E402


def _load_raw_nodes(out_dir: Path) -> list[VideoNode] | None:
    """从缓存重建未结构化的原始节点（含 PPT 文本与讲解）。"""
    cache = out_dir / "raw_nodes.json"
    if not cache.exists():
        return None
    try:
        payload = json.loads(cache.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    nodes: list[VideoNode] = []
    for item in payload:
        known = {k: v for k, v in item.items() if k in VideoNode.__dataclass_fields__}
        known.pop("duration", None)
        nodes.append(VideoNode(**known))
    return nodes or None


def _save_raw_nodes(out_dir: Path, nodes: list[VideoNode]) -> None:
    (out_dir / "raw_nodes.json").write_text(
        json.dumps([n.to_dict() for n in nodes], ensure_ascii=False, indent=1),
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="视频 → 知识点节点")
    parser.add_argument("video")
    parser.add_argument("--out", default="./video_out")
    parser.add_argument("--threshold", type=float, default=0.05)
    parser.add_argument("--no-ocr", action="store_true")
    parser.add_argument("--no-asr", action="store_true")
    parser.add_argument("--no-llm", action="store_true")
    parser.add_argument("--no-refine", action="store_true", help="跳过最佳帧挑选")
    parser.add_argument("--resume", action="store_true", help="复用 raw_nodes.json 缓存")
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    t_start = time.perf_counter()

    print("=" * 68)
    print("知言 · 视频内容解析")
    print("=" * 68)
    print(f"视频: {args.video}")
    print(f"输出: {out_dir}")

    vnodes: list[VideoNode] | None = None
    if args.resume:
        vnodes = _load_raw_nodes(out_dir)
        if vnodes:
            print(f"\n[resume] 复用缓存：{len(vnodes)} 个原始节点（跳过抽帧/OCR/ASR）")

    if vnodes is None:
        # ---------- 1. 时间轴（优先标题带，回退场景检测） ----------
        print("\n[1/6] 切分知识点…")
        seg_source = "title-band"
        raw_nodes = nodes_from_title_cuts(args.video, out_dir / "frames")
        if not raw_nodes:
            print("      标题带切分不可用，回退场景检测")
            seg_source = "scene"
            raw_nodes = build_nodes(args.video, args.threshold)
        print(f"      策略={seg_source}，{len(raw_nodes)} 个知识点区间")

        # ---------- 2. 帧 ----------
        print("\n[2/6] 抽帧…")
        if seg_source == "title-band":
            print("      标题带切分已选好代表帧，跳过选帧")
        elif args.no_refine:
            from app.video.pipeline import extract_frames

            raw_nodes = extract_frames(args.video, raw_nodes, out_dir / "frames")
        else:
            raw_nodes = refine_nodes(args.video, raw_nodes, out_dir / "frames")
        print(f"      {sum(1 for n in raw_nodes if n.frame_path)}/{len(raw_nodes)} 帧就绪")

        # ---------- 3. OCR ----------
        slide_texts: list[str] = [""] * len(raw_nodes)
        confs = [0.0] * len(raw_nodes)
        if not args.no_ocr:
            print("\n[3/6] OCR 识别 PPT 文字…")
            for i, n in enumerate(raw_nodes):
                if not n.frame_path:
                    continue
                res = ocr_image(n.frame_path)
                slide_texts[i] = res["text"]
                confs[i] = res["confidence"]
                head = (res["lines"][0] if res["lines"] else "(空)")[:34]
                print(f"      #{i:02d} conf={res['confidence']:.2f} 行数={len(res['lines']):2d} | {head}")
            print(f"      引擎: {engine_name()}")
        else:
            print("\n[3/6] 跳过 OCR")

        # ---------- 4. ASR ----------
        sentences: list[dict] = []
        if not args.no_asr:
            print("\n[4/6] 语音转写（FunASR Paraformer）…")
            wav = extract_audio(args.video, out_dir / "audio.wav")
            t0 = time.perf_counter()
            sentences = transcribe(wav)
            print(f"      {len(sentences)} 句，用时 {time.perf_counter()-t0:.1f}s")
        else:
            print("\n[4/6] 跳过 ASR")

        vnodes = [
            VideoNode(
                index=n.index,
                start=n.start,
                end=n.end,
                frame_path=n.frame_path,
                slide_text=slide_texts[i],
                narration=narration_for_range(sentences, n.start, n.end),
                ocr_confidence=confs[i],
            )
            for i, n in enumerate(raw_nodes)
        ]
        _save_raw_nodes(out_dir, vnodes)

    # ---------- 5. 合并过度切分 ----------
    print("\n[5/6] 合并同一页 PPT 的过度切分…")
    before = len(vnodes)
    vnodes = merge_similar_nodes(vnodes)
    print(f"      {before} 段 → {len(vnodes)} 个知识点")
    for v in vnodes:
        extra = f" (合并自 {len(v.merged_from)+1} 段)" if v.merged_from else ""
        head = (v.slide_text.splitlines() or ["?"])[0][:30]
        print(f"      #{v.index:02d} {v.start:>7.1f}s→{v.end:>7.1f}s  {head}{extra}")

    # ---------- 6. 结构化 ----------
    print("\n[6/6] 节点结构化…")
    vnodes = asyncio.run(structure_nodes_async(vnodes, use_llm=not args.no_llm))

    # 结构化失败必须暴露：以前这里只打一行「[结构化失败]」就继续，
    # 导致 LLM 网关挂掉时整门课没有总结、资产却标 READY。
    from app.video.fuse import structure_stats

    st = structure_stats(vnodes)
    if st["failed"]:
        print(f"\n✗ 结构化失败 {st['failed']}/{st['total']} 个（序号 {st['failed_indexes'][:10]}）")
        print("  已中止，不写出 nodes.json —— 请检查 LLM 网关后重跑。")
        return 2
    for v in vnodes:
        print(f"     #{v.index:02d} {v.title[:36]}  关键点={len(v.key_points)} 术语={len(v.terms)}")

    # ---------- 输出 ----------
    payload = {
        "source": str(Path(args.video).name),
        "source_path": str(Path(args.video).resolve()),
        "duration": vnodes[-1].end if vnodes else 0,
        "node_count": len(vnodes),
        "nodes": [v.to_dict() for v in vnodes],
    }
    out_json = out_dir / "nodes.json"
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    detail_dir = out_dir / "detail"
    detail_dir.mkdir(exist_ok=True)
    for v in vnodes:
        (detail_dir / f"node_{v.index:03d}.md").write_text(
            f"# {v.title}\n\n"
            f"- 时间: {v.start}s → {v.end}s ({v.duration}s)\n"
            f"- OCR 置信度: {v.ocr_confidence}\n"
            f"- 合并自: {[v.index, *v.merged_from]}\n\n"
            f"## 总结\n{v.summary}\n\n"
            f"## 关键点\n" + "\n".join(f"- {p}" for p in v.key_points) + "\n\n"
            f"## PPT 原文\n{v.slide_text}\n\n"
            f"## 老师讲解\n{v.narration}\n\n"
            f"## 老师额外补充\n" + "\n".join(f"- {p}" for p in v.teacher_additions) + "\n\n"
            f"## 术语\n" + "\n".join(f"- **{t.get('term')}**：{t.get('meaning')}" for t in v.terms) + "\n",
            encoding="utf-8",
        )

    elapsed = time.perf_counter() - t_start
    print("\n" + "=" * 68)
    print(f"✓ 完成：{len(vnodes)} 个知识点，用时 {elapsed:.1f}s")
    print(f"  节点数据: {out_json}")
    print(f"  逐节点详情: {detail_dir}")
    print("=" * 68)
    return 0


if __name__ == "__main__":
    sys.exit(main())
