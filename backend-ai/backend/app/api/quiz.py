"""练习判分接口：客观题直接判，简答题用模型判，结果回写学习画像。"""
from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..agent.llm import get_chat_model
from ..memory import store as db

router = APIRouter(prefix="/api/quiz", tags=["quiz"])

JUDGE_PROMPT = """你是助教，正在批改一道简答题。

题目：{stem}
参考答案：{answer}
学生作答：{response}

请判断学生作答是否抓住了参考答案的核心要点。只输出 JSON：
{{"correct": true/false, "feedback": "一句话评语，指出对在哪、缺什么", "score": 0 到 1 之间的小数}}
不要输出任何其他内容。"""


class SubmitRequest(BaseModel):
    session_id: str
    quiz: dict
    answers: dict[str, str]


def _judge_objective(question: dict, response: str) -> tuple[bool, str]:
    expected = str(question.get("answer", "")).strip().upper()[:1]
    given = (response or "").strip().upper()[:1]
    if not given:
        return False, "未作答"
    if given == expected:
        return True, "回答正确"
    return False, f"正确答案是 {expected}"


async def _judge_short(question: dict, response: str) -> tuple[bool, str]:
    if not (response or "").strip():
        return False, "未作答"
    try:
        llm = get_chat_model(temperature=0.1, streaming=False)
        resp = await llm.ainvoke(
            JUDGE_PROMPT.format(
                stem=question.get("stem", ""),
                answer=question.get("answer", ""),
                response=response,
            )
        )
        text = resp.content if isinstance(resp.content, str) else str(resp.content)
        text = text.strip()
        if text.startswith("```"):
            import re

            text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
            text = re.sub(r"\n?```$", "", text)
        start, end = text.find("{"), text.rfind("}")
        data = json.loads(text[start : end + 1]) if start != -1 else {}
        correct = bool(data.get("correct"))
        feedback = str(data.get("feedback") or ("回答正确" if correct else "要点未覆盖"))
        return correct, feedback
    except Exception as exc:  # noqa: BLE001 - 判分失败不能让答题卡崩掉
        return False, f"自动判分暂不可用（{type(exc).__name__}），请对照参考答案自查"


@router.post("/submit")
async def submit(body: SubmitRequest) -> dict:
    if db.get_session(body.session_id) is None:
        raise HTTPException(status_code=404, detail="会话不存在")

    questions = body.quiz.get("questions") or []
    if not questions:
        raise HTTPException(status_code=400, detail="题目为空")

    results = []
    correct_count = 0
    wrong_topics: list[str] = []

    for q in questions:
        qid = q.get("id", "")
        response = (body.answers or {}).get(qid, "")
        if q.get("type") == "single":
            ok, feedback = _judge_objective(q, response)
        else:
            ok, feedback = await _judge_short(q, response)
        if ok:
            correct_count += 1
        else:
            wrong_topics.append(q.get("stem", "")[:40])
        results.append(
            {
                "id": qid,
                "correct": ok,
                "feedback": feedback,
                "expected": q.get("answer", ""),
                "explanation": q.get("explanation", ""),
            }
        )

    total = len(questions)
    score = round(correct_count / total * 100) if total else 0

    quiz_id = body.quiz.get("id") or uuid.uuid4().hex[:12]
    chapter = str(body.quiz.get("chapter") or "全课程")
    db.save_quiz(quiz_id, body.session_id, chapter, questions, body.answers or {}, correct_count, total)

    # 错题回写长期画像，形成「做题 → 发现薄弱点」的闭环。
    # 必须带 user_id：否则写进 'local'，真实用户下次读不到自己的薄弱点，
    # 而且可能把 A 学生的错题写到 B 学生（以及所有人）的画像里。
    session = db.get_session(body.session_id) if body.session_id else None
    quiz_user = (session or {}).get("user_id") or "local"
    if wrong_topics:
        existing = db.get_profile(user_id=quiz_user).get("薄弱点", "")
        merged = existing
        for topic in wrong_topics:
            if topic and topic not in merged:
                merged = f"{merged}；{topic}" if merged else topic
        db.set_profile("薄弱点", merged[:400], user_id=quiz_user)
    db.set_profile(
        "最近练习",
        f"{chapter} 正确率 {score}%（{correct_count}/{total}）",
        user_id=quiz_user,
    )

    return {
        "quiz_id": quiz_id,
        "score": score,
        "correct": correct_count,
        "total": total,
        "results": results,
        "profile": db.get_profile(user_id=quiz_user),
    }


@router.get("/stats")
async def stats() -> dict:
    return db.quiz_stats()
