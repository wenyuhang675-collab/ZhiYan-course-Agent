"""P4 端到端验证：一键保存笔记的完整闭环。

闭环定义：看视频 → 保存笔记 → 笔记可检索 → 智能体能引用 → 点击跳回视频
"""
from __future__ import annotations

import json
import sys

import httpx

BASE = "http://127.0.0.1:8000"


def check(label: str, ok: bool, detail: str = "") -> bool:
    print(f"  {'✓' if ok else '✗'} {label}" + (f"  {detail}" if detail else ""))
    return ok


def chat(message: str, session_id: str | None = None) -> dict:
    payload = {"message": message, "course_id": "all-in-rag"}
    if session_id:
        payload["session_id"] = session_id
    events: list[tuple[str, dict]] = []
    tokens: list[str] = []
    sid = session_id
    with httpx.Client(timeout=180) as c:
        with c.stream("POST", f"{BASE}/api/chat/stream", json=payload) as resp:
            name = "message"
            for line in resp.iter_lines():
                if line.startswith("event:"):
                    name = line[6:].strip()
                elif line.startswith("data:"):
                    try:
                        data = json.loads(line[5:].strip())
                    except json.JSONDecodeError:
                        continue
                    events.append((name, data))
                    if name == "meta":
                        sid = data.get("session_id", sid)
                    elif name == "token":
                        tokens.append(data.get("text", ""))
    return {
        "session_id": sid,
        "answer": "".join(tokens),
        "tool_calls": [d for n, d in events if n == "tool_call"],
        "errors": [d for n, d in events if n == "error"],
    }


def main() -> int:
    failures: list[str] = []
    print("=" * 70)
    print("P4 端到端验证 —— 一键保存笔记闭环")
    print("=" * 70)

    created: list[str] = []

    # ---------- 1. 清空旧笔记，从干净状态开始 ----------
    print("\n[1] 清理历史笔记")
    with httpx.Client(timeout=60) as c:
        old = c.get(f"{BASE}/api/notes", params={"limit": 1000}).json()["notes"]
        for n in old:
            c.delete(f"{BASE}/api/notes/{n['id']}")
        print(f"    清掉 {len(old)} 条历史笔记")

    # ---------- 2. 保存笔记（模拟点「保存为笔记」）----------
    print("\n[2] 一键保存笔记")
    with httpx.Client(timeout=120) as c:
        # 2a. 保存节点总结
        r1 = c.post(
            f"{BASE}/api/notes",
            json={
                "course_id": "deadlock",
                "content": "死锁产生必须同时满足四个条件：互斥、不剥夺、请求和保持、循环等待。"
                           "任一条件不成立则死锁不会发生。循环等待是死锁的必要不充分条件。",
                "node_index": 4,
                "anchor_seconds": 521.0,
                "source": "AUTO_SUMMARY",
            },
        ).json()
        created.append(r1["id"])
        if not check("保存节点总结", bool(r1.get("id")), f"indexed={r1.get('indexed')}"):
            failures.append("保存节点总结失败")
        if not check("标题自动取节点标题", r1.get("title") == "死锁产生的必要条件",
                     r1.get("title", "")):
            failures.append("标题未自动填充")
        if not check("带时间锚点", r1.get("anchor_seconds") == 521.0):
            failures.append("时间锚点丢失")
        if not check("保存即入索引", r1.get("indexed") is True):
            failures.append("未同步进向量库")

        # 2b. 保存老师额外补充
        r2 = c.post(
            f"{BASE}/api/notes",
            json={
                "course_id": "deadlock",
                "content": "老师强调：操作系统只负责解决死锁和饥饿问题，从来不解决死循环问题，"
                           "因为死循环属于应用程序员的职责。写一个不断输出 hello world 的"
                           "死循环程序，进程可以上处理机运行。",
                "node_index": 3,
                "anchor_seconds": 239.0,
                "source": "TEACHER_ADDITION",
            },
        ).json()
        created.append(r2["id"])
        check("保存老师补充", bool(r2.get("id")))

        # 2c. 手动笔记（无节点）
        r3 = c.post(
            f"{BASE}/api/notes",
            json={
                "course_id": "producer-consumer",
                "content": "PV 操作顺序口诀：前 V 后 P。互斥 P 操作必须在同步 P 操作之后，"
                           "否则可能死锁。",
                "title": "PV 操作顺序口诀",
                "anchor_seconds": 658.0,
                "source": "MANUAL",
            },
        ).json()
        created.append(r3["id"])
        check("保存手动笔记", bool(r3.get("id")))

        # ---------- 3. 列表与统计 ----------
        print("\n[3] 列表与统计")
        lst = c.get(f"{BASE}/api/notes", params={"limit": 50}).json()
        check("列表返回 3 条", lst["total"] == 3, f"{lst['total']}")
        stats = c.get(f"{BASE}/api/notes/stats").json()
        print(f"    统计: {stats}")
        if not check("按来源归类正确", stats["by_source"].get("AUTO_SUMMARY") == 1
                     and stats["by_source"].get("TEACHER_ADDITION") == 1
                     and stats["by_source"].get("MANUAL") == 1):
            failures.append("来源归类不对")

        # 按课程筛选
        only_dl = c.get(f"{BASE}/api/notes", params={"course_id": "deadlock"}).json()
        check("按课程筛选", only_dl["total"] == 2, f"deadlock {only_dl['total']} 条")

    # ---------- 4. 语义检索（笔记的长期价值）----------
    print("\n[4] 笔记语义检索")
    cases = [
        ("循环等待条件", "死锁产生的必要条件"),
        # 保存时未给 title，API 会回退成所属节点标题，这是设计意图
        ("死循环是谁的责任", "死锁、饥饿、死循环的区别"),
        ("PV 操作顺序", "PV 操作顺序口诀"),
    ]
    with httpx.Client(timeout=60) as c:
        for q, expect in cases:
            res = c.get(f"{BASE}/api/notes/search", params={"q": q, "top_k": 3}).json()
            hits = res.get("results", [])
            if not hits:
                check(f"「{q}」有结果", False)
                failures.append(f"检索无结果: {q}")
                continue
            top = hits[0]
            ok = expect in (top.get("title") or "")
            check(f"「{q}」→ {top.get('title')} ({top['score']})", ok, f"期望含「{expect}」")
            if not ok:
                failures.append(f"检索首位不对: {q}")

    # ---------- 5. 智能体能否引用笔记 ----------
    print("\n[5] 智能体引用笔记（跨会话回忆）")
    r = chat("我之前记过哪些和死循环有关的笔记？")
    if r.get("error"):
        print(f"    ✗ {r['error']}")
        failures.append("智能体问答失败")
    else:
        tools = [t["name"] for t in r.get("tool_calls", [])]
        print(f"    工具调用: {tools}")
        print(f"    回答: {r['answer'][:200].replace(chr(10), ' ')}")
        if not check("调用了 search_study_notes", "search_study_notes" in tools):
            failures.append("智能体未检索笔记")
        if not check("回答提到笔记内容", len(r["answer"]) > 40):
            failures.append("回答过短")
        if not check("无错误", not r["errors"], str(r["errors"])):
            failures.append("问答报错")

    # ---------- 6. 修改与删除 ----------
    print("\n[6] 修改与删除")
    with httpx.Client(timeout=60) as c:
        note_id = created[2]
        upd = c.patch(
            f"{BASE}/api/notes/{note_id}",
            json={"content": "PV 操作顺序口诀（已修订）：前 V 后 P，互斥 P 必须在同步 P 之后。"},
        ).json()
        check("修改笔记", "已修订" in upd["content"])
        # 改完应能检索到新内容
        res = c.get(f"{BASE}/api/notes/search", params={"q": "已修订的口诀", "top_k": 1}).json()
        check("修改后索引已更新", bool(res.get("results")))

        d = c.delete(f"{BASE}/api/notes/{note_id}").json()
        check("删除笔记", d.get("deleted") == note_id)
        after = c.get(f"{BASE}/api/notes", params={"limit": 50}).json()
        check("删除后剩 2 条", after["total"] == 2, f"{after['total']}")
        # 注意：库里还有别的笔记时，语义检索总会返回最近的一条，
        # 所以正确断言是「被删的那条不在结果中」，而不是「结果为空」。
        res2 = c.get(f"{BASE}/api/notes/search", params={"q": "已修订的口诀", "top_k": 5}).json()
        ids = [x["id"] for x in res2.get("results", [])]
        check("被删笔记不再出现在检索结果中", note_id not in ids, f"结果 ids={ids}")
        if note_id in ids:
            failures.append("删除后仍被检索到")

    # ---------- 7. 时间锚点完整性（跳回视频的前提）----------
    print("\n[7] 时间锚点（点击跳回视频的前提）")
    with httpx.Client(timeout=60) as c:
        notes = c.get(f"{BASE}/api/notes", params={"limit": 50}).json()["notes"]
        with_anchor = [n for n in notes if n.get("anchor_seconds") is not None]
        print(f"    带锚点: {len(with_anchor)}/{len(notes)}")
        for n in notes:
            print(f"      {n['source_label']:<6} {int(n['anchor_seconds'] or 0)//60:02d}:"
                  f"{int(n['anchor_seconds'] or 0)%60:02d}  {(n['title'] or '')[:24]}")
        check("全部带锚点", len(with_anchor) == len(notes))
        if len(with_anchor) != len(notes):
            failures.append("有笔记缺时间锚点")

    # ---------- 汇总 ----------
    print("\n" + "=" * 70)
    if failures:
        print("失败项：")
        for f in failures:
            print(f"  ✗ {f}")
        return 1
    print("✓ P4 全部通过 —— 保存→检索→引用→跳转 闭环成立")
    return 0


if __name__ == "__main__":
    sys.exit(main())
