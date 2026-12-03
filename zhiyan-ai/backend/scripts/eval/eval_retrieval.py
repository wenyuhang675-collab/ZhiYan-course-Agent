"""检索层评估：不依赖 LLM，纯代码判定，最客观。

指标：
  Hit@1      —— 首位命中期望知识点的比例（最严格）
  Hit@3      —— 前三条里包含期望知识点的比例（实用标准）
  MRR        —— 平均倒数排名（0-1，越大越好）
  CrossCourse —— 跨课程题是否召回了多门课

这是整套评估的**地基**：检索不对，后面生成再好也是错的。
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from cases import CASES, EvalCase, resolve_course  # noqa: E402


def hit_rank(results: list[dict], case: EvalCase) -> int | None:
    """期望知识点在结果里排第几（1-based）。None 表示没命中。"""
    if case.expect_node is None or case.course_id is None:
        return None
    want_course = resolve_course(case.course_id)
    for i, r in enumerate(results, start=1):
        if r.get("course_id") == want_course and int(r.get("node_index", -1)) == case.expect_node:
            return i
    return None


def main() -> int:
    from app.video import index as node_index

    print("=" * 72)
    print("检索层基线评估（纯代码判定，无 LLM）")
    print("=" * 72)

    single = [c for c in CASES if c.category not in ("cross_course", "out_of_scope")]
    cross = [c for c in CASES if c.category == "cross_course"]

    hits1 = hits3 = 0
    ranks: list[int] = []
    rows: list[dict] = []

    print(f"\n[单课程检索] {len(single)} 条")
    print(f"{'问题':<34}{'期望':<10}{'命中排名':<8}{'首位结果'}")
    print("-" * 100)

    for case in single:
        results = node_index.search(
            case.question, course_id=resolve_course(case.course_id), top_k=5
        )
        rank = hit_rank(results, case)
        first = results[0] if results else None
        first_desc = (
            f"{first['course_id'][:8]}#{first['node_index']} {first['title'][:16]}"
            if first
            else "(无)"
        )
        q = case.question[:32]
        expect = f"{case.course_id}#{case.expect_node}"
        rank_s = str(rank) if rank else "✗"
        print(f"{q:<34}{expect:<10}{rank_s:<8}{first_desc}")
        rows.append(
            {
                "question": case.question,
                "category": case.category,
                "expect": expect,
                "rank": rank,
                "first": first_desc,
                "n_results": len(results),
            }
        )
        if rank == 1:
            hits1 += 1
        if rank and rank <= 3:
            hits3 += 1
        if rank:
            ranks.append(rank)

    n = len(single)
    print("\n" + "-" * 100)
    print(f"  Hit@1 = {hits1}/{n} = {hits1 / n:.1%}")
    print(f"  Hit@3 = {hits3}/{n} = {hits3 / n:.1%}")
    print(f"  MRR   = {statistics.mean(1.0 / r for r in ranks):.4f}" if ranks else "  MRR   = 0")

    # ---------- 跨课程 ----------
    print(f"\n[跨课程检索] {len(cross)} 条")
    cross_ok = 0
    for case in cross:
        results = node_index.search(case.question, course_id=None, top_k=5)
        courses = {r["course_id"] for r in results}
        multi = len(courses) >= 2
        # 跨课程题要求：至少召回 2 门课，或首位相关度高
        top_score = results[0]["score"] if results else 0
        ok = multi or top_score >= 0.5
        if ok:
            cross_ok += 1
        print(
            f"  {'✓' if ok else '✗'} {case.question[:34]:<36} "
            f"课程={sorted(courses)} 首位分={top_score:.3f}"
        )
    print(f"  跨课程召回率 = {cross_ok}/{len(cross)}")

    # ---------- 落盘 ----------
    out = Path(__file__).resolve().parent.parent.parent / "eval_out"
    out.mkdir(exist_ok=True)
    summary = {
        "n_single": n,
        "hit_at_1": round(hits1 / n, 4),
        "hit_at_3": round(hits3 / n, 4),
        "mrr": round(statistics.mean(1.0 / r for r in ranks), 4) if ranks else 0.0,
        "cross_course_recall": round(cross_ok / len(cross), 4) if cross else 0.0,
        "rows": rows,
    }
    (out / "retrieval_baseline.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(f"\n结果已写入: {out / 'retrieval_baseline.json'}")

    # ---------- 判定 ----------
    print("\n" + "=" * 72)
    ok_hit3 = hits3 / n >= 0.8
    ok_mrr = (statistics.mean(1.0 / r for r in ranks) if ranks else 0) >= 0.6
    print(f"Hit@3 ≥ 80% ? {'✓' if ok_hit3 else '✗'} ({hits3/n:.1%})")
    print(f"MRR ≥ 0.60 ? {'✓' if ok_mrr else '✗'}")
    if ok_hit3 and ok_mrr:
        print("\n✓ 检索层达到可用基线")
        return 0
    print("\n⚠ 检索层未达基线，需要优化（见失败项）")
    return 1


if __name__ == "__main__":
    sys.exit(main())
