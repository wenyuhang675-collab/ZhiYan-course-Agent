"""第二步：用评估环境（独立 venv）跑 ragas 打分。

输入：eval_out/dataset.json（由主环境 export_dataset.py 导出）
输出：eval_out/generation_baseline.json

设计说明：
  分两步是因为 ragas 会降级 openai/langchain，与主应用冲突。
  本脚本**只依赖 ragas + langchain_openai**，不 import 任何 app 代码。

用法：
    ..\\eval\\.venv\\Scripts\\python.exe scripts\\eval\\eval_generation.py
    ..\\eval\\.venv\\Scripts\\python.exe scripts\\eval\\eval_generation.py --limit 6
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# 兼容层必须在 import ragas 之前
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ragas_compat  # noqa: F401,E402

OUT_DIR = Path(__file__).resolve().parent.parent.parent / "eval_out"
DATASET = OUT_DIR / "dataset.json"


def make_llm():
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=os.getenv("LLM_MODEL", "trae/DeepSeek-V4-Flash"),
        base_url=os.getenv("LLM_BASE_URL", "http://127.0.0.1:8326/v1"),
        api_key=os.getenv("LLM_API_KEY", ""),
        temperature=0,  # 评估必须可复现
    )


def make_embeddings():
    """ragas 的 answer_relevancy 需要 embeddings。

    优先用网关 /v1/embeddings；不支持则退回本地 bge（评估环境需装 fastembed）。
    """
    from langchain_openai import OpenAIEmbeddings

    base_url = os.getenv("LLM_BASE_URL", "http://127.0.0.1:8326/v1")
    api_key = os.getenv("LLM_API_KEY", "")
    model = os.getenv("EMBEDDING_MODEL", "bge-small-zh-v1.5")

    try:
        emb = OpenAIEmbeddings(model=model, base_url=base_url, api_key=api_key,
                               check_embedding_ctx_length=False)
        emb.embed_query("探测")
        print(f"[embeddings] 网关 embedding 可用（{model}）")
        return emb
    except Exception as exc:  # noqa: BLE001
        print(f"[embeddings] 网关不支持（{type(exc).__name__}: {str(exc)[:60]}）")

    # 退回本地 bge：评估环境只需装 fastembed
    try:
        from fastembed import TextEmbedding
        from langchain_core.embeddings import Embeddings

        class LocalBge(Embeddings):
            def __init__(self) -> None:
                cache = Path(__file__).resolve().parent.parent / "app" / "data" / "models"
                local = cache / "bge-small-zh-v1.5"
                if local.exists():
                    self._m = TextEmbedding(
                        model_name="BAAI/bge-small-zh-v1.5", specific_model_path=str(local)
                    )
                else:
                    self._m = TextEmbedding(model_name="BAAI/bge-small-zh-v1.5",
                                            cache_dir=str(cache))

            def embed_documents(self, texts):
                return [v.tolist() for v in self._m.embed(list(texts))]

            def embed_query(self, text):
                return next(iter(self._m.embed([text]))).tolist()

        print("[embeddings] 使用本地 bge-small-zh")
        return LocalBge()
    except Exception as exc:  # noqa: BLE001
        print(f"[embeddings] 本地 bge 也不可用：{type(exc).__name__}")
        return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="只跑前 N 条")
    parser.add_argument("--skip-relevancy", action="store_true",
                        help="跳过 answer_relevancy（该指标需要 embeddings）")
    args = parser.parse_args()

    if not DATASET.exists():
        print(f"❌ 缺少数据集：{DATASET}")
        print("   请先用主环境跑：python scripts/eval/export_dataset.py")
        return 1

    rows = json.loads(DATASET.read_text(encoding="utf-8"))
    if args.limit:
        rows = rows[: args.limit]

    print("=" * 72)
    print("生成层基线评估（ragas）")
    print("=" * 72)
    print(f"[数据集] {len(rows)} 条（来自 {DATASET.name}）")

    from datasets import Dataset

    ds = Dataset.from_dict(
        {
            "question": [r["question"] for r in rows],
            "answer": [r["answer"] for r in rows],
            "contexts": [r["contexts"] for r in rows],
            "ground_truth": [r["ground_truth"] for r in rows],
        }
    )

    llm = make_llm()
    emb = None if args.skip_relevancy else make_embeddings()

    from ragas import evaluate
    from ragas.metrics import answer_relevancy, context_precision, context_recall, faithfulness
    from ragas.run_config import RunConfig

    metrics = [faithfulness, context_precision, context_recall]
    if emb is not None:
        metrics.append(answer_relevancy)

    print(f"[指标] {[m.name for m in metrics]}")
    print("[提示] 每条样本要多次调用模型判断，请稍候…\n")

    result = evaluate(
        dataset=ds,
        metrics=metrics,
        llm=llm,
        embeddings=emb,
        raise_exceptions=False,
        run_config=RunConfig(max_workers=4, timeout=240),
    )

    # ---------- 汇总 ----------
    summary: dict = {"n_samples": len(rows), "metrics": {}, "detail": []}
    print("\n" + "=" * 72)
    print("基线分数")
    print("=" * 72)

    try:
        df = result.to_pandas()
    except Exception as exc:  # noqa: BLE001
        print(f"DataFrame 转换失败: {exc}")
        df = None

    # ragas 0.2.x 的 EvaluationResult 不能直接 result[name] 取值，
    # 正确做法是从 to_pandas() 的列均值取（df 上面已算好）
    for m in metrics:
        score = None
        if df is not None and m.name in df.columns:
            try:
                mean_val = float(df[m.name].mean())
                if mean_val == mean_val:  # 排除 NaN
                    score = mean_val
            except (TypeError, ValueError):
                score = None
        if score is not None and score != score:  # NaN
            score = None
        summary["metrics"][m.name] = None if score is None else round(score, 4)
        if score is not None:
            bar = "█" * int(score * 20) + "░" * (20 - int(score * 20))
            print(f"  {m.name:<20} {score:.3f}  {bar}")
        else:
            print(f"  {m.name:<20} (未测出)")

    # ---------- 逐样本明细 ----------
    if df is not None:
        for i, (_, row) in enumerate(df.iterrows()):
            # 注意：ragas 0.2.x 的 DataFrame 列名是 user_input / response /
            # retrieved_contexts / reference，不是 question / answer / contexts
            item = {
                "question": row.get("user_input"),
                "category": rows[i]["category"] if i < len(rows) else "",
                "answer": str(row.get("response"))[:250],
                "ground_truth": str(row.get("reference"))[:250],
            }
            for m in metrics:
                val = row.get(m.name)
                item[m.name] = None if val is None or str(val) == "nan" else float(val)
            summary["detail"].append(item)

        # 最差样本（找 bad case）
        for metric_name in ("faithfulness", "context_precision"):
            if metric_name not in df.columns:
                continue
            valid = df[df[metric_name].notna()]
            if len(valid) == 0:
                continue
            low = valid.nsmallest(min(3, len(valid)), metric_name)
            print(f"\n最需关注（{metric_name} 最低）：")
            for _, row in low.iterrows():
                print(f"  {row[metric_name]:.3f}  {str(row['user_input'])[:46]}")
                print(f"         回答: {str(row['response'])[:110]}")

    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / "generation_baseline.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(f"\n结果已写入: {OUT_DIR / 'generation_baseline.json'}")

    # ---------- 判定 ----------
    print("\n" + "=" * 72)
    thresholds = {
        "faithfulness": 0.80,
        "context_precision": 0.70,
        "context_recall": 0.70,
        "answer_relevancy": 0.70,
    }
    labels = {
        "faithfulness": "忠实度（不编造）",
        "context_precision": "上下文精确度（检索准）",
        "context_recall": "上下文召回（召回全）",
        "answer_relevancy": "答案相关性（答得切题）",
    }
    failed = []
    for name, th in thresholds.items():
        val = summary["metrics"].get(name)
        if val is None:
            print(f"  ⚠ {labels[name]}: 未测出")
            continue
        ok = val >= th
        print(f"  {'✓' if ok else '✗'} {labels[name]} ≥ {th}  实际 {val:.3f}")
        if not ok:
            failed.append(name)

    if failed:
        print(f"\n⚠ {len(failed)} 项未达基线：{failed}")
        return 1
    print("\n✓ 生成层达到可用基线")
    return 0


if __name__ == "__main__":
    sys.exit(main())
