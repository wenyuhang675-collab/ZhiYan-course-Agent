"""第一步：用主环境（有全部应用依赖）导出评估数据集。

为什么分两步：
  ragas 会强制降级 openai/langchain 版本，与主应用冲突 → 必须用独立 venv。
  但独立 venv 里没有 langchain_chroma / fastembed 等应用依赖。
  解法：主环境只负责「取数据」（检索 + 读节点），导出 JSON；
       评估环境只负责「打分」（纯 ragas），不碰应用代码。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from cases import CASES  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent.parent.parent / "eval_out"


def main() -> int:
    from app.video import index as node_index
    from app.video import store as node_store

    OUT_DIR.mkdir(exist_ok=True)

    rows = []
    skipped = 0
    for case in CASES:
        if case.category == "out_of_scope":
            # 超纲题由专门的评估处理（考察会不会编），不进 ragas 数据集
            continue

        results = node_index.search(case.question, course_id=case.course_id, top_k=3)
        contexts: list[str] = []
        answer = ""
        top_nodes: list[dict] = []

        for i, r in enumerate(results):
            node = node_store.get_node(r["course_id"], int(r["node_index"]))
            if node is None:
                continue
            # 上下文 = 模型实际能看到的资料（PPT 原文 + 老师讲解）
            ctx = (
                f"【PPT】{node.get('slide_text') or ''}\n"
                f"【讲解】{node.get('narration') or ''}"
            )
            contexts.append(ctx[:1200])
            top_nodes.append(
                {"course_id": r["course_id"], "node_index": r["node_index"], "title": node.get("title")}
            )
            if i == 0:
                answer = node.get("summary") or ""

        if not answer or not contexts:
            print(f"  ⚠ 跳过（无上下文或回答）: {case.question[:40]}")
            skipped += 1
            continue

        rows.append(
            {
                "question": case.question,
                "answer": answer,
                "contexts": contexts,
                "ground_truth": case.ground_truth,
                "category": case.category,
                "expect_node": f"{case.course_id}#{case.expect_node}"
                if case.course_id
                else None,
                "retrieved_nodes": top_nodes,
            }
        )

    out = OUT_DIR / "dataset.json"
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

    print("=" * 60)
    print(f"数据集已导出：{len(rows)} 条（跳过 {skipped} 条）")
    print(f"  {out}")
    print("=" * 60)
    for r in rows[:3]:
        print(f"\nQ: {r['question']}")
        print(f"A: {r['answer'][:90]}…")
        print(f"C: {len(r['contexts'])} 条上下文，首位 {r['retrieved_nodes'][0]['title'][:22]}")
    return 0 if rows else 1


if __name__ == "__main__":
    sys.exit(main())
