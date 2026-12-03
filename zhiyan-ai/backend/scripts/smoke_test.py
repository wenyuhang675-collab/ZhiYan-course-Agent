"""端到端 SSE 冒烟测试。"""
from __future__ import annotations

import json
import sys
import time

import httpx

BASE = "http://127.0.0.1:8000"


def chat(message: str, session_id: str | None = None) -> dict:
    payload = {"message": message, "course_id": "all-in-rag"}
    if session_id:
        payload["session_id"] = session_id

    events: list[tuple[str, dict]] = []
    tokens: list[str] = []
    sid = session_id

    with httpx.Client(timeout=180) as client:
        with client.stream("POST", f"{BASE}/api/chat/stream", json=payload) as resp:
            if resp.status_code != 200:
                return {"error": f"HTTP {resp.status_code}", "session_id": sid}
            event_name = "message"
            for line in resp.iter_lines():
                if line.startswith("event:"):
                    event_name = line[6:].strip()
                elif line.startswith("data:"):
                    raw = line[5:].strip()
                    try:
                        data = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    events.append((event_name, data))
                    if event_name == "meta":
                        sid = data.get("session_id", sid)
                    elif event_name == "token":
                        tokens.append(data.get("text", ""))

    answer = "".join(tokens)
    result = {
        "session_id": sid,
        "answer": answer,
        "events": [e for e, _ in events],
        "tool_calls": [d for e, d in events if e == "tool_call"],
        "citations": [d for e, d in events if e == "citations"],
        "errors": [d for e, d in events if e == "error"],
    }
    return result


def show(label: str, res: dict) -> None:
    print(f"\n=== {label} ===")
    if res.get("error"):
        print(f"  ERR: {res['error']}")
        return
    ev = res["events"]
    summary: dict[str, int] = {}
    for e in ev:
        summary[e] = summary.get(e, 0) + 1
    print(f"  session: {res['session_id']}")
    print(f"  events : {summary}")
    tools = [t["name"] for t in res["tool_calls"]]
    print(f"  tools  : {tools}")
    cites = res["citations"][0] if res["citations"] else []
    print(f"  cites  : {len(cites)} 条" + (f" → {cites[0]['chapter']} · {cites[0]['section']}" if cites else ""))
    print(f"  errors : {res['errors']}")
    ans = res["answer"].replace("\n", " ")
    print(f"  answer : len={len(res['answer'])} | {ans[:120]}")


def main() -> int:
    print("=" * 70)
    print("知言 Agent · 端到端冒烟测试")
    print("=" * 70)

    failures: list[str] = []

    r1 = chat("什么是 RAG 的双阶段架构？")
    show("场景1 · 基础问答（检索+引用）", r1)
    if not r1.get("answer"):
        failures.append("场景1 回答为空")
    if not r1.get("tool_calls"):
        failures.append("场景1 未触发工具调用")
    if not r1.get("citations"):
        failures.append("场景1 未返回引用")

    sid = r1.get("session_id")
    r2 = chat("再详细讲讲刚才提到的分块约束", session_id=sid)
    show("场景2 · 追问（短期记忆）", r2)
    if not r2.get("answer"):
        failures.append("场景2 回答为空（短期记忆链路异常）")

    r3 = chat("给我出 3 道第 2 章的练习题", session_id=r2.get("session_id"))
    show("场景3 · 出题（generate_quiz）", r3)
    if "generate_quiz" not in [t["name"] for t in r3.get("tool_calls", [])]:
        failures.append("场景3 未调用 generate_quiz")

    r4 = chat("请记住：我的学习目标是入门 RAG，薄弱点是 RRF 融合。我之前学到哪了？")
    show("场景4a · 写入长期记忆", r4)

    r5 = chat("我之前学到哪了？")
    show("场景4b · 新会话读取画像", r5)
    if "get_learning_profile" not in [t["name"] for t in r5.get("tool_calls", [])]:
        failures.append("场景4b 未调用 get_learning_profile")

    try:
        with httpx.Client(timeout=20) as c:
            prof = c.get(f"{BASE}/api/profile").json()
            print(f"\n=== 学习画像 ===\n  {prof}")
            sessions = c.get(f"{BASE}/api/sessions").json()
            print(f"\n=== 会话列表 ===\n  共 {len(sessions['sessions'])} 个会话")
            sb = c.get(f"{BASE}/api/health").json()
            print(f"\n=== 健康检查 ===\n  ok={sb['ok']} model={sb['llm']['model']} chunks={sb['index']['chunks']} mode={sb['retrieval']['mode']}")
        if not prof.get("profile"):
            failures.append("长期画像为空")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"接口检查失败：{exc}")

    print("\n" + "=" * 70)
    if failures:
        print("失败项：")
        for f in failures:
            print(f"  ✗ {f}")
        return 1
    print("✓ 全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
