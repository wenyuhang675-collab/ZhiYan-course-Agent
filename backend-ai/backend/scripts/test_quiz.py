"""练习题交互卡片链路验证。"""
from __future__ import annotations

import json
import sys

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
        "quizzes": [d for n, d in events if n == "quiz"],
        "errors": [d for n, d in events if n == "error"],
        "tool_calls": [d for n, d in events if n == "tool_call"],
    }


def main() -> int:
    print("=" * 68)
    print("练习题交互卡片 · 链路验证")
    print("=" * 68)
    failures: list[str] = []

    print("\n[1] 让智能体出题…")
    r = chat("给我出 3 道第 2 章的练习题")
    print(f"    session : {r['session_id']}")
    print(f"    tools   : {[t['name'] for t in r['tool_calls']]}")
    print(f"    errors  : {r['errors']}")
    print(f"    答案    : {r['answer'][:100]}")

    if not r["quizzes"]:
        print("    ✗ 没有收到 quiz 事件")
        failures.append("未收到 quiz 事件")
        quiz = None
    else:
        quiz = r["quizzes"][0]
        print(f"\n[2] quiz 事件结构：")
        print(f"    id       : {quiz.get('id')}")
        print(f"    chapter  : {quiz.get('chapter')}")
        print(f"    difficulty: {quiz.get('difficulty')}")
        print(f"    题数     : {len(quiz.get('questions', []))}")
        print(f"    引用     : {len(quiz.get('citations', []))} 条")
        for q in quiz.get("questions", []):
            print(f"\n    [{q['id']}] type={q['type']}")
            print(f"      题干: {q['stem'][:80]}")
            if q["options"]:
                for o in q["options"]:
                    print(f"        - {o[:70]}")
            print(f"      答案: {q['answer']}")
            print(f"      解析: {q['explanation'][:70]}")
            print(f"      引用: {q['reference']}")
            if not q.get("stem"):
                failures.append(f"{q['id']} 题干为空")
            if q["type"] == "single" and not q.get("options"):
                failures.append(f"{q['id']} 选择题无选项")

    if quiz:
        print("\n[3] 提交全部正确答案（期望满分）…")
        right = {q["id"]: q["answer"] for q in quiz["questions"]}
        res = httpx.post(
            f"{BASE}/api/quiz/submit",
            json={"session_id": r["session_id"], "quiz": quiz, "answers": right},
            timeout=120,
        ).json()
        print(f"    HTTP     : {res}")
        print(f"    得分     : {res['score']}（{res['correct']}/{res['total']}）")
        for item in res["results"]:
            print(f"      {item['id']}: correct={item['correct']} | {item['feedback'][:60]}")

        print("\n[4] 提交全部错误答案（期望 0 分，并记录薄弱点）…")
        wrong = {}
        for q in quiz["questions"]:
            if q["type"] == "single":
                others = [c for c in "ABCD" if c != q["answer"]]
                wrong[q["id"]] = others[0] if others else "Z"
            else:
                wrong[q["id"]] = "我完全不知道"
        res2 = httpx.post(
            f"{BASE}/api/quiz/submit",
            json={"session_id": r["session_id"], "quiz": quiz, "answers": wrong},
            timeout=180,
        ).json()
        print(f"    得分     : {res2['score']}（{res2['correct']}/{res2['total']}）")
        print(f"    画像     : {res2['profile']}")
        if res2["score"] != 0:
            failures.append(f"全错应得 0 分，实际 {res2['score']}")
        if "薄弱点" not in res2["profile"]:
            failures.append("错题未写入薄弱点")

    print("\n[5] 练习统计接口…")
    stats = httpx.get(f"{BASE}/api/quiz/stats", timeout=30).json()
    print(f"    {stats}")
    if stats.get("attempts", 0) < 2:
        failures.append("统计次数不足")

    print("\n" + "=" * 68)
    if failures:
        print("失败项：")
        for f in failures:
            print(f"  ✗ {f}")
        return 1
    print("✓ 练习题卡片链路全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
