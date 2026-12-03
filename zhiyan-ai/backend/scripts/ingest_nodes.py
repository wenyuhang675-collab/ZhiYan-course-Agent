"""把解析出的知识点入库并建立向量索引。

用法：
    python scripts/ingest_nodes.py                    # 导入 video_out 下所有视频
    python scripts/ingest_nodes.py --only deadlock    # 只导入某个
    python scripts/ingest_nodes.py --no-index         # 只入库，不建向量索引

数据来源：backend/video_out/<slug>/nodes.json（由 scripts/ingest_video.py 产出）
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.memory import store as db  # noqa: E402
from app.video import index as node_index  # noqa: E402
from app.video import store as nodes  # noqa: E402
from app.video.store import node_id  # noqa: E402

BACKEND = Path(__file__).resolve().parent.parent
VIDEO_OUT = BACKEND / "video_out"

# 视频清单（slug → 元信息）；与 demo/videos.py 保持一致
META: dict[str, dict[str, str]] = {
    "deadlock": {
        "title": "2.4.1 死锁的概念",
        "category": "操作系统",
        "note": "概念辨析型：16 页 PPT，含歌词类比与哲学家进餐图示",
    },
    "producer-consumer": {
        "title": "2.3.5 生产者-消费者问题",
        "category": "操作系统",
        "note": "推演型：含 P/V 操作代码与缓冲区图示",
    },
}


def ingest_one(slug: str, do_index: bool = True) -> dict | None:
    src = VIDEO_OUT / slug / "nodes.json"
    if not src.exists():
        print(f"  跳过 {slug}：缺 {src}")
        return None

    payload = json.loads(src.read_text(encoding="utf-8"))
    meta = META.get(slug, {})
    title = meta.get("title") or payload.get("source", slug)

    # 写节点
    count = nodes.replace_nodes(slug, payload["nodes"])
    # 写课程
    nodes.upsert_course(
        course_id=slug,
        title=title,
        category=meta.get("category", ""),
        note=meta.get("note", ""),
        source=payload.get("source", ""),
        source_path=payload.get("source_path", ""),
        duration=payload.get("duration", 0.0),
        node_count=count,
    )

    indexed = 0
    if do_index:
        indexed = node_index.index_course(slug)

    print(f"  ✓ {slug:<18} {count:>2} 个知识点入库" + (f"，{indexed} 条向量" if do_index else ""))
    return {"slug": slug, "nodes": count, "indexed": indexed}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", help="只导入指定 slug")
    parser.add_argument("--no-index", action="store_true", help="跳过向量索引")
    args = parser.parse_args()

    db.get_conn()  # 建表

    print("=" * 66)
    print("知识点入库" + ("（跳过向量索引）" if args.no_index else " + 向量索引"))
    print("=" * 66)

    if args.only:
        slugs = [args.only]
    else:
        slugs = sorted(p.name for p in VIDEO_OUT.iterdir() if p.is_dir())

    results = []
    for slug in slugs:
        item = ingest_one(slug, do_index=not args.no_index)
        if item:
            results.append(item)

    s = nodes.stats()
    print("=" * 66)
    print(f"课程 {s['courses']} 门 | 知识点 {s['nodes']} 个 | 覆盖时长 {s['covered_seconds']:.0f}s")
    if not args.no_index:
        vi = node_index.index_stats()
        print(f"向量索引：{vi.get('collection')} 共 {vi.get('count')} 条")
        if vi.get("error"):
            print(f"  ⚠ {vi['error']}")

    # 自检：检索与进度对齐
    if results:
        print("\n自检")
        print("-" * 66)
        for q in ("死锁产生的四个必要条件", "PV操作的顺序能否改变"):
            hits = node_index.search(q, top_k=2)
            if hits:
                top = hits[0]
                print(f"  检索「{q}」→ {top['course_id']} #{top['node_index']} "
                      f"{top['title'][:22]} @{top['start']:.0f}s (score={top['score']})")
            else:
                print(f"  检索「{q}」→ 无结果")

        for slug, sec in (("deadlock", 523.0), ("producer-consumer", 700.0)):
            n = nodes.node_at(slug, sec)
            if n:
                print(f"  进度对齐 {slug}@{sec:.0f}s → #{n['index']} {n['title'][:26]} "
                      f"({n['start']:.0f}-{n['end']:.0f}s)")

    return 0 if results else 1


if __name__ == "__main__":
    sys.exit(main())
