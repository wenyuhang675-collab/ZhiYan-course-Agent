"""P2 端到端验证：入库 / 检索 / 进度对齐 / 旁听问答。

关键验证点：同一个问题在不同播放位置，旁听智能体应该给出**不同的答案**，
因为它看到的是不同节点的 PPT 与讲解 —— 这就是「带着位置思考」。
"""
from __future__ import annotations

import json
import sys

import httpx

BASE = "http://127.0.0.1:8000"


def check(label: str, ok: bool, detail: str = "") -> bool:
    print(f"  {'✓' if ok else '✗'} {label}" + (f"  {detail}" if detail else ""))
    return ok


def chat(course_id: str, message: str, seconds: float, session_id: str | None = None) -> dict:
    payload: dict = {"message": message, "seconds": seconds}
    if session_id:
        payload["session_id"] = session_id

    events: list[tuple[str, dict]] = []
    tokens: list[str] = []
    sid = session_id
    with httpx.Client(timeout=180) as client:
        with client.stream(
            "POST", f"{BASE}/api/courses/{course_id}/chat/stream", json=payload
        ) as resp:
            if resp.status_code != 200:
                return {"error": f"HTTP {resp.status_code}"}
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
        "meta": next((d for n, d in events if n == "meta"), {}),
        "node_context": next((d for n, d in events if n == "node_context"), None),
        "tool_calls": [d for n, d in events if n == "tool_call"],
        "citations": [d for n, d in events if n == "citations"],
        "errors": [d for n, d in events if n == "error"],
    }


def main() -> int:
    failures: list[str] = []
    print("=" * 70)
    print("P2 端到端验证")
    print("=" * 70)

    # ---------- 1. 数据层 ----------
    print("\n[1] 数据层")
    with httpx.Client(timeout=30) as c:
        stats = c.get(f"{BASE}/api/courses/stats").json()
        courses = c.get(f"{BASE}/api/courses").json()["courses"]

    print(f"    课程 {stats['courses']} 门 | 知识点 {stats['nodes']} 个 | "
          f"覆盖 {stats['covered_seconds']:.0f}s | 向量 {stats['vector']['count']} 条")
    if not check("课程数 ≥ 2", stats["courses"] >= 2):
        failures.append("课程数不足")
    if not check("知识点入库", stats["nodes"] >= 14, f"{stats['nodes']}"):
        failures.append("知识点数量异常")
    if not check("向量索引完整", stats["vector"]["count"] == stats["nodes"],
                 f"{stats['vector']['count']} vs {stats['nodes']}"):
        failures.append("向量数与知识点数不一致")

    # ---------- 2. 进度对齐 ----------
    print("\n[2] 进度对齐（node-at）")
    with httpx.Client(timeout=30) as c:
        samples = [
            ("deadlock", 10.0, 1),
            ("deadlock", 523.0, 4),
            ("deadlock", 1000.0, 7),
            ("producer-consumer", 700.0, 4),
        ]
        for slug, sec, expect in samples:
            r = c.get(f"{BASE}/api/courses/{slug}/node-at", params={"seconds": sec}).json()
            got = r["node"]["index"] if r.get("node") else None
            ok = check(f"{slug}@{sec:.0f}s → #{got}（期望 #{expect}）", got == expect)
            if not ok:
                failures.append(f"{slug}@{sec} 定位错误")

    # ---------- 3. 节点总结接口 ----------
    print("\n[3] 节点级总结接口")
    with httpx.Client(timeout=30) as c:
        s = c.get(f"{BASE}/api/courses/deadlock/nodes/4/summary").json()
    check("返回总结", bool(s.get("summary")), s.get("summary", "")[:50])
    check("含关键点", len(s.get("key_points") or []) > 0, f"{len(s.get('key_points') or [])} 条")
    check("含老师补充", len(s.get("teacher_additions") or []) > 0,
          f"{len(s.get('teacher_additions') or [])} 条")
    if not s.get("summary"):
        failures.append("节点总结为空")

    # ---------- 4. 跨课程检索 ----------
    print("\n[4] 跨课程语义检索")
    with httpx.Client(timeout=60) as c:
        r = c.get(f"{BASE}/api/courses/search", params={"q": "四个必要条件", "top_k": 3}).json()
    hits = r.get("results", [])
    check("检索有结果", bool(hits), f"{len(hits)} 条")
    if hits:
        top = hits[0]
        print(f"    首位: {top['course_id']} #{top['node_index']} {top['title'][:26]} @{top['start']:.0f}s score={top['score']}")
        if not check("首位命中死锁课", top["course_id"] == "deadlock"):
            failures.append("检索首位不对")

    # ---------- 5. 旁听问答：同样的问题，不同位置 ----------
    print("\n[5] 旁听智能体 —— 同一问题在不同位置的回答差异")
    print("    问题：「这里讲的是什么？」")

    r_a = chat("deadlock", "这里讲的是什么？", seconds=560.0)
    if r_a.get("error"):
        print(f"    ✗ 请求失败: {r_a['error']}")
        failures.append("旁听问答失败")
    else:
        ctx = r_a.get("node_context") or {}
        print(f"\n    @560s 命中节点 #{ctx.get('index')}《{ctx.get('title', '')}》")
        print(f"    错误: {r_a['errors']}")
        print(f"    回答: {r_a['answer'][:150].replace(chr(10), ' ')}")
        if not check("节点上下文正确", ctx.get("index") == 4):
            failures.append("旁听上下文节点不对")
        if not check("有回答", len(r_a["answer"]) > 30):
            failures.append("旁听回答过短")
        ans_a = r_a["answer"]

    r_b = chat("deadlock", "这里讲的是什么？", seconds=950.0)
    if not r_b.get("error"):
        ctx_b = r_b.get("node_context") or {}
        print(f"\n    @950s 命中节点 #{ctx_b.get('index')}《{ctx_b.get('title', '')}》")
        print(f"    回答: {r_b['answer'][:150].replace(chr(10), ' ')}")
        # 950s 落在 #6（894.5–956.8s）区间内
        if not check("另一位置定位正确", ctx_b.get("index") == 6):
            failures.append("第二处位置定位不对")
        if r_a.get("error") is None:
            differ = r_a["answer"][:80] != r_b["answer"][:80]
            if not check("两处回答不同（说明真的在看位置）", differ):
                failures.append("不同位置回答了相同内容")
    else:
        failures.append("第二处旁听问答失败")

    # ---------- 6. 需要检索其他节点的追问 ----------
    print("\n[6] 跨节点检索（当前节点不足以回答时）")
    r_c = chat("deadlock", "死锁的四个必要条件分别是什么意思？", seconds=100.0)
    if not r_c.get("error"):
        tools = [t["name"] for t in r_c.get("tool_calls", [])]
        print(f"    工具调用: {tools}")
        print(f"    回答: {r_c['answer'][:170].replace(chr(10), ' ')}")
        if not check("触发了检索", "search_nodes" in tools):
            failures.append("未触发跨节点检索")
        if not check("有回答", len(r_c["answer"]) > 50):
            failures.append("跨节点回答过短")
    else:
        failures.append("跨节点问答失败")

    # ---------- 汇总 ----------
    print("\n" + "=" * 70)
    if failures:
        print("失败项：")
        for f in failures:
            print(f"  ✗ {f}")
        return 1
    print("✓ P2 全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
