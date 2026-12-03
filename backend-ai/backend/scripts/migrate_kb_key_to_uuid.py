"""迁移：把所有知识点/课程/笔记的 key 统一为平台课程 UUID。

为什么要迁移：
  旧设计用语义化 slug（deadlock / producer-consumer）做知识库 key，
  平台 UUID 到 slug 的映射写在 Spring 的 application.yml 里。
  这意味着**每接入一门新课程都要手改 yml**，而且「上传视频」和「绑定课程」
  是两套 key，容易对不上。

  课程 = 视频（1:1）确定后，直接用平台课程 UUID 做 key：
    - 上传时把 course_id 传下来，知识点直接落在该 UUID 下
    - Spring 无需再维护 slug 映射
    - 检索按 UUID 过滤，和平台课程列表天然对齐

迁移内容：
  video_courses.id           slug → UUID
  video_nodes.course_id      slug → UUID
  study_notes.course_id      slug → UUID
  Chroma metadata course_id  slug → UUID（整集合重建）

顺带整理：
  把测试上传产生的孤儿课程（无 local_course_id 的「028-2-3-1-同步与互斥的基本概念」）
  绑定到平台真实课程「进程同步互斥」的 UUID 上——它本来就是那门课的视频。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

MIGRATION = {
    # 旧 slug -> (平台课程 UUID, 迁移后展示标题可留空表示保持不变)
    "deadlock": "8959e440-c534-11f0-bbfe-d4939027e4ff",
    "producer-consumer": "6720d5d5-c534-11f0-bbfe-d4939027e4ff",
    "028-2-3-1-同步与互斥的基本概念": "764d1773-c52f-11f0-bbfe-d4939027e4ff",
}


def main() -> int:
    from app.memory.store import get_conn
    from app.video import store as node_store

    conn = get_conn()
    print("=" * 66)
    print("迁移：知识库 key 统一为平台课程 UUID")
    print("=" * 66)

    existing = {c["id"] for c in node_store.list_courses()}
    print(f"\n迁移前课程: {sorted(existing)}")

    for old_key, uuid in MIGRATION.items():
        if old_key not in existing:
            print(f"  · 跳过 {old_key}（不存在）")
            continue
        if old_key == uuid:
            print(f"  · 跳过 {old_key}（已是 UUID）")
            continue

        # 目标 key 是否已被占用（重复迁移保护）
        already = conn.execute(
            "SELECT id FROM video_courses WHERE id=?", (uuid,)
        ).fetchone()
        if already:
            print(f"  ⚠ {uuid} 已存在，删除旧的 {old_key}")
            conn.execute("DELETE FROM video_courses WHERE id=?", (old_key,))
            conn.execute("DELETE FROM video_nodes WHERE course_id=?", (old_key,))
            conn.commit()
            continue

        n_nodes = conn.execute(
            "SELECT COUNT(*) AS c FROM video_nodes WHERE course_id=?", (old_key,)
        ).fetchone()["c"]
        n_notes = conn.execute(
            "SELECT COUNT(*) AS c FROM study_notes WHERE course_id=?", (old_key,)
        ).fetchone()["c"]

        conn.execute(
            "UPDATE video_courses SET id=?, local_course_id=?, updated_at=? WHERE id=?",
            (uuid, uuid, __import__("time").time(), old_key),
        )
        conn.execute(
            "UPDATE video_nodes SET course_id=? WHERE course_id=?", (uuid, old_key)
        )
        conn.execute(
            "UPDATE study_notes SET course_id=? WHERE course_id=?", (uuid, old_key)
        )
        # 资产表里如果引用了旧 slug，一并更新
        try:
            conn.execute(
                "UPDATE video_assets SET slug=? WHERE slug=?", (uuid, old_key)
            )
        except Exception:  # noqa: BLE001
            pass
        conn.commit()
        print(f"  ✓ {old_key} → {uuid[:8]}…（{n_nodes} 个知识点，{n_notes} 条笔记）")

    # 清理没有平台 UUID 的孤儿课程（它们是测试上传产生的，不该独立存在）
    orphans = [
        r["id"]
        for r in conn.execute(
            "SELECT id FROM video_courses WHERE local_course_id IS NULL"
        ).fetchall()
    ]
    if orphans:
        print(f"\n发现孤儿课程 {len(orphans)} 个，清理：")
        for o in orphans:
            conn.execute("DELETE FROM video_courses WHERE id=?", (o,))
            conn.execute("DELETE FROM video_nodes WHERE course_id=?", (o,))
            conn.execute("DELETE FROM study_notes WHERE course_id=?", (o,))
            print(f"  ✓ 已删除 {o}")
        conn.commit()

    # ---- 重建向量索引（集合 key 变了，整集合重建最稳）----
    print("\n重建向量索引…")
    from app.video import index as node_index

    try:
        vs = node_index.build_vectorstore()
        vs.delete_collection()
        print("  ✓ 旧集合已删除")
    except Exception as exc:  # noqa: BLE001
        print(f"  · 删除旧集合跳过（{type(exc).__name__}）")

    courses = node_store.list_courses()
    total = 0
    for c in courses:
        cnt = node_index.index_course(c["id"])
        total += cnt or 0
        print(f"  ✓ {c['id'][:8]}… {c['title'][:24]} → {cnt} 个向量")

    print("\n" + "=" * 66)
    print(f"迁移完成：{len(courses)} 门课程，{total} 个向量")
    for c in courses:
        print(f"  {c['id']}  {c['title'][:30]}  nodes={c['node_count']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
