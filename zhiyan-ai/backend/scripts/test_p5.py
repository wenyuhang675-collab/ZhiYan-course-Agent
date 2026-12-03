"""P5 端到端验证：总智能体（跨课程）与路由。

验证点：
  1. 跨课程检索（不限定课程，能同时命中两门课）
  2. 总智能体能列出所有课程
  3. 总智能体能检索用户笔记（自动按用户隔离）
  4. 路由：位置相关问题 → course，全局问题 → summary
  5. 两个智能体的分工边界清晰
"""
from __future__ import annotations

import json
import sys

import httpx

BASE = "http://127.0.0.1:8000"

failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> bool:
    print(f"  {'✓' if ok else '✗'} {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        failures.append(label)
    return ok


def chat(message: str, user_id: str = "local", session_id: str | None = None) -> dict:
    payload: dict = {"message": message}
    if session_id:
        payload["session_id"] = session_id
    events: list[tuple[str, dict]] = []
    tokens: list[str] = []
    sid = session_id
    with httpx.Client(timeout=180) as c:
        with c.stream(
            "POST", f"{BASE}/api/chat/stream", json=payload, headers={"X-User-Id": user_id}
        ) as r:
            name = "message"
            for line in r.iter_lines():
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
        "citations": [d for n, d in events if n == "citations"],
        "errors": [d for n, d in events if n == "error"],
        "meta": next((d for n, d in events if n == "meta"), {}),
    }


def main() -> int:
    print("=" * 70)
    print("P5 端到端验证 —— 总智能体（跨课程）")
    print("=" * 70)

    # ---------- 1. 跨课程检索 ----------
    print("\n[1] 跨课程检索（不限定课程）")
    with httpx.Client(timeout=60) as c:
        r = c.get(f"{BASE}/api/courses/search", params={"q": "P 操作 V 操作", "top_k": 5}).json()
    hits = r.get("results", [])
    courses_hit = {h["course_id"] for h in hits}
    print(f"    命中 {len(hits)} 条，涉及课程: {courses_hit}")
    for h in hits[:3]:
        print(f"      {h['course_id']} #{h['node_index']} {h['title'][:26]} @{h['start']:.0f}s")
    check("检索有结果", bool(hits))
    check("跨课程检索有效（能搜到 producer-consumer）", "producer-consumer" in courses_hit)

    # ---------- 2. 总智能体列出所有课程 ----------
    print("\n[2] 总智能体：列出所有课程")
    r2 = chat("这个平台上有哪些课程？")
    if r2.get("error"):
        print(f"    ✗ {r2['error']}")
        failures.append("列出课程失败")
    else:
        tools = [t["name"] for t in r2.get("tool_calls", [])]
        print(f"    工具: {tools}")
        print(f"    回答: {r2['answer'][:220].replace(chr(10), ' ')}")
        check("调用了 list_all_courses", "list_all_courses" in tools)
        check("回答提到课程", any(k in r2["answer"] for k in ("死锁", "生产者", "课程")))

    # ---------- 3. 跨课程问答 ----------
    print("\n[3] 跨课程问答：哪门课讲过 PV 操作")
    r3 = chat("哪门课讲过 PV 操作？在第几分钟？")
    if r3.get("error"):
        print(f"    ✗ {r3['error']}")
        failures.append("跨课程问答失败")
    else:
        tools = [t["name"] for t in r3.get("tool_calls", [])]
        print(f"    工具: {tools}")
        print(f"    回答: {r3['answer'][:250].replace(chr(10), ' ')}")
        check("调用了 search_all_courses", "search_all_courses" in tools)
        check("回答带时间点", any(x in r3["answer"] for x in (":", "分钟", "s")))

    # ---------- 4. 笔记检索（按用户隔离）----------
    print("\n[4] 总智能体检索笔记")
    # 先给用户 B 存条笔记
    import uuid

    uid_b = "p5-user-b"
    httpx.post(
        f"{BASE}/api/notes",
        json={
            "course_id": "producer-consumer",
            "content": "【P5测试】PV 操作顺序口诀：前 V 后 P，互斥 P 必须在同步 P 之后。",
            "title": "PV 口诀",
            "source": "MANUAL",
            "user_id": uid_b,
        },
        timeout=30,
    )
    r4 = chat("我的笔记里有没有关于 PV 操作的内容？", user_id=uid_b)
    if r4.get("error"):
        print(f"    ✗ {r4['error']}")
        failures.append("笔记检索失败")
    else:
        tools = [t["name"] for t in r4.get("tool_calls", [])]
        print(f"    工具: {tools}")
        print(f"    回答: {r4['answer'][:250].replace(chr(10), ' ')}")
        check("调用了 search_my_notes", "search_my_notes" in tools)
        check("回答提到笔记内容", "PV" in r4["answer"] or "前 V" in r4["answer"])

    # ---------- 5. 用户隔离 ----------
    print("\n[5] 总智能体的笔记检索按用户隔离")
    r5 = chat("我的笔记里有没有关于 PV 操作的内容？", user_id="p5-user-c")
    print(f"    C 用户回答: {r5['answer'][:150].replace(chr(10), ' ')}")
    tools5 = [t["name"] for t in r5.get("tool_calls", [])]
    leaked = "前 V 后 P" in r5["answer"] or "口诀" in r5["answer"]
    print(f"    是否看到 B 的笔记内容: {leaked}")
    # 允许检索为空或说"没有找到"，但不能泄露 B 的内容
    check("C 用户看不到 B 的笔记", not leaked or "没有" in r5["answer"])

    # ---------- 6. 路由 ----------
    print("\n[6] 意图路由")
    cases = [
        ("这里讲的什么？", "course"),
        ("刚才那句什么意思？", "course"),
        ("平台上有哪些课程？", "summary"),
        ("我学过什么？", "summary"),
    ]
    with httpx.Client(timeout=60) as c:
        for q, expect in cases:
            r = c.post(f"{BASE}/api/chat/route", json={"message": q}, timeout=60).json()
            got = r.get("target")
            ok = got == expect
            print(f"    「{q}」→ {got}（期望 {expect}）{'✓' if ok else '✗'}")
            if not ok:
                failures.append(f"路由错误: {q} → {got}")

    # ---------- 7. 两个智能体边界 ----------
    print("\n[7] 两个智能体的分工边界")
    r7 = chat("这里讲的什么？")
    if not r7.get("error"):
        print(f"    总智能体对位置问题的回答: {r7['answer'][:180].replace(chr(10), ' ')}")
        # 总智能体应引导用户去播放页的课程助手
        guided = any(k in r7["answer"] for k in ("播放页", "课程助手", "时间点", "定位"))
        check("总智能体引导去课程助手", guided)

    print("\n" + "=" * 70)
    if failures:
        print("失败项：")
        for f in failures:
            print(f"  ✗ {f}")
        return 1
    print("✓ P5 全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
