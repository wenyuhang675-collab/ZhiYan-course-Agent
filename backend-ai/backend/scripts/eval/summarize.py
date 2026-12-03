"""汇总所有基线分数，生成最终报告数据。

输入：
  eval_out/retrieval_baseline.json   检索层
  eval_out/generation_baseline.json  生成层（ragas）
  eval_out/honesty_baseline.json     诚实性

用法：python scripts/eval/summarize.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent.parent / "eval_out"


def load(name: str) -> dict | None:
    p = OUT / name
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def main() -> int:
    retrieval = load("retrieval_baseline.json")
    generation = load("generation_baseline.json")
    honesty = load("honesty_baseline.json")

    summary: dict = {"layers": {}}

    if retrieval:
        summary["layers"]["retrieval"] = {
            "n_samples": retrieval["n_single"],
            "hit_at_1": retrieval["hit_at_1"],
            "hit_at_3": retrieval["hit_at_3"],
            "mrr": retrieval["mrr"],
            "cross_course_recall": retrieval["cross_course_recall"],
        }

    if generation:
        summary["layers"]["generation"] = {
            "n_samples": generation["n_samples"],
            **{k: v for k, v in generation["metrics"].items()},
        }

    if honesty:
        summary["layers"]["honesty"] = {
            "n_samples": honesty["n_samples"],
            "rate": honesty["rate"],
        }

    print("=" * 72)
    print("质量基线总览")
    print("=" * 72)

    r = summary["layers"].get("retrieval", {})
    if r:
        print(f"\n【检索层】（{r['n_samples']} 条单课程题）")
        print(f"  Hit@1              {r['hit_at_1']:.1%}   首位就命中的比例")
        print(f"  Hit@3              {r['hit_at_3']:.1%}   前三条含正确答案")
        print(f"  MRR                {r['mrr']:.3f}    平均倒数排名")
        print(f"  跨课程召回率        {r['cross_course_recall']:.1%}   跨课程题命中多门课")

    g = summary["layers"].get("generation", {})
    if g:
        print(f"\n【生成层】（{g['n_samples']} 条，ragas）")
        for k in ("faithfulness", "context_precision", "context_recall", "answer_relevancy"):
            if g.get(k) is not None:
                print(f"  {k:<20} {g[k]:.3f}")

    h = summary["layers"].get("honesty", {})
    if h:
        print(f"\n【诚实性】（{h['n_samples']} 条超纲题）")
        print(f"  诚实率             {h['rate']:.1%}   明确说「没有」而非编造")

    (OUT / "baseline_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(f"\n汇总已写入: {OUT / 'baseline_summary.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
