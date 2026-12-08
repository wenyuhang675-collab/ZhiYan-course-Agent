"""总智能体的工具集：跨课程检索 + 学习画像 + 笔记 + 路由。

与课程旁听智能体的区别：
  - 旁听：锁定单个视频，注入当前节点上下文，回答「这里讲的什么」
  - 总智能体：跨所有课程/知识点/笔记检索，回答「我学过什么」「哪门课讲过 X」
"""
from __future__ import annotations

import asyncio
import json

from langchain_core.tools import tool
from langgraph.config import get_config

from ..memory import store as db
from ..notes import store as notes
from ..video import index as node_index
from ..video import store as nodes
from .tools import CITATION_MARKER, QUIZ_MARKER, _extract_json, _normalize_quiz


def _current_user() -> str:
    """从 LangGraph config 取当前用户 id。"""
    try:
        cfg = get_config() or {}
        return (cfg.get("configurable") or {}).get("user_id") or "local"
    except Exception:  # noqa: BLE001
        return "local"


def _fmt_time(sec: float) -> str:
    sec = int(max(0, sec))
    return f"{sec // 60:02d}:{sec % 60:02d}"


@tool
def list_all_courses() -> str:
    """列出平台上所有已接入知识点解析的课程。回答「有哪些课」「我该学哪些」时使用。"""
    courses = nodes.list_courses()
    if not courses:
        return "（还没有课程接入知识点解析）"
    lines = [f"共 {len(courses)} 门课："]
    for c in courses:
        lines.append(
            f"- 《{c['title']}》({c['category'] or '未分类'}) "
            f"{c['node_count']} 个知识点，视频 {int(c['duration'] // 60)} 分钟"
        )
    return "\n".join(lines)


@tool
def search_all_courses(query: str, top_k: int = 5) -> str:
    """跨课程检索知识点（不限定某门课）。回答「哪门课讲过 X」「关于 X 的内容在哪」时使用。

    Args:
        query: 检索词，中文。
        top_k: 返回条数，默认 5。
    """
    hits = node_index.search(query, course_id=None, top_k=top_k)
    if not hits:
        return "（没有找到相关内容）"
    blocks = []
    for i, h in enumerate(hits, start=1):
        blocks.append(
            f"[{i}] 《{h.get('course_title') or h['course_id']}》 知识点 #{h['node_index']} {h['title']}"
            f"（{_fmt_time(h['start'])}–{_fmt_time(h['end'])}，相关度 {h['score']}）\n"
            f"{h.get('summary') or h.get('snippet', '')}"
        )
    payload = [
        {
            "idx": i,
            "course_id": h["course_id"],
            "node_index": h["node_index"],
            "title": h["title"],
            "start": h["start"],
            "end": h["end"],
            "score": h["score"],
            "chapter": f"《{h.get('course_title') or h['course_id']}》",
            "section": h["title"],
            "snippet": (h.get("summary") or h.get("snippet", ""))[:160],
            "content": h.get("summary") or h.get("snippet", ""),
            "source": h["course_id"],
        }
        for i, h in enumerate(hits, start=1)
    ]
    return "\n\n".join(blocks) + CITATION_MARKER + json.dumps(payload, ensure_ascii=False)


@tool
def search_my_notes(query: str, top_k: int = 5) -> str:
    """检索学生自己保存的学习笔记（自动按用户隔离）。回答「我记过什么」「我的笔记里有没有 X」时使用。

    Args:
        query: 检索词，中文。
        top_k: 返回条数，默认 5。
    """
    hits = notes.search_notes(query, top_k=top_k, user_id=_current_user())
    if not hits:
        return "（没有找到相关笔记）"
    names = {c["id"]: c["title"] for c in nodes.list_courses() if c.get("title")}
    lines = [f"找到 {len(hits)} 条相关笔记："]
    for h in hits:
        anchor = h.get("anchor_seconds")
        where = f"（{_fmt_time(anchor)}）" if anchor else ""
        lines.append(
            f"- 《{names.get(h['course_id'], h['course_id'])}》 {h.get('source_label') or '笔记'} "
            f"{h.get('title') or ''}{where}\n  {h['content'][:180]}"
        )
    return "\n".join(lines)


@tool
def get_my_profile() -> str:
    """读取学生的学习画像（目标 / 进度 / 薄弱点）。回答「我学到哪了」时使用。"""
    profile = db.get_profile(user_id=_current_user())
    if not profile:
        return "（还没有记录学习目标或进度）"
    return "学生学习画像：\n" + "\n".join(f"- {k}：{v}" for k, v in profile.items())


@tool
def get_course_outline(course_id: str) -> str:
    """获取某门课的知识点大纲（含时间轴）。回答「这门课讲什么」时使用。

    Args:
        course_id: 课程 id（slug），例如 deadlock、producer-consumer。
    """
    items = nodes.list_nodes(course_id)
    if not items:
        return f"（课程 {course_id} 没有知识点数据）"
    title = (nodes.get_course(course_id) or {}).get("title") or course_id
    lines = [f"《{title}》共 {len(items)} 个知识点："]
    for n in items:
        lines.append(f"- #{n['index']} {n['title']}（{_fmt_time(n['start'])}–{_fmt_time(n['end'])}）")
    return "\n".join(lines)


QUIZ_PROMPT_CROSS = """你是课程助教。请严格基于下列课程资料出 {count} 道{difficulty}练习题。

课程资料：
{context}

要求：
1. 题目必须完全来自资料内容，不要引入资料之外的知识。
2. 题型混合：至少 2 道单选（options 为 A/B/C/D 四项），其余可为「简答」（options 为空数组）。
3. 每题给出参考答案、解析，以及对应的资料引用编号（reference 为资料里的 [n] 编号）。

只输出 JSON，不要任何解释性文字或 Markdown 代码块标记。格式：
{{
  "chapter": "{chapter}",
  "difficulty": "{difficulty}",
  "questions": [
    {{
      "id": "q1",
      "type": "single",
      "stem": "题干",
      "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
      "answer": "A",
      "explanation": "解析",
      "reference": [1]
    }},
    {{
      "id": "q2",
      "type": "short",
      "stem": "简答题干",
      "options": [],
      "answer": "参考答案要点",
      "explanation": "解析",
      "reference": [2]
    }}
  ]
}}"""


@tool
async def generate_quiz(
    topic: str = "", count: int = 3, difficulty: str = "中等", course_id: str = ""
) -> str:
    """生成练习题（选择题 + 简答题），以交互卡片展示给学生作答。

    学生想练习、想自测、说「给我出几道题」时使用。

    Args:
        topic: 出题主题关键词，例如「死锁」「检索优化」；留空则从课程整体出题。
        count: 题目数量，默认 3。
        difficulty: 难度，可选「简单」「中等」「困难」。
        course_id: 限定某门课出题（课程 id）；留空则跨课程检索。
    """
    from .llm import get_chat_model

    # 检索范围：指定课程则限定该课，否则跨全部课程
    scope = course_id.strip() if course_id and course_id.strip() else None
    query = topic.strip() or "核心知识点"
    hits = await asyncio.to_thread(node_index.search, query, scope, 5)
    if not hits:
        return "（没有找到可用于出题的课程内容，换个主题试试）"

    context = "\n\n".join(
        f"[{i}] {h.get('course_title') or h['course_id']} · {h['title']}"
        f"（{_fmt_time(h['start'])}–{_fmt_time(h['end'])}）\n"
        f"{h.get('summary') or h.get('snippet', '')}"
        for i, h in enumerate(hits, start=1)
    )
    citations = [
        {
            "idx": i,
            "course_id": h["course_id"],
            "course_title": h.get("course_title") or h["course_id"],
            "node_index": h["node_index"],
            "title": h["title"],
            "start": h["start"],
            "end": h["end"],
            "snippet": (h.get("summary") or h.get("snippet", ""))[:160],
        }
        for i, h in enumerate(hits, start=1)
    ]

    llm = get_chat_model(temperature=0.4, streaming=False)
    resp = await llm.ainvoke(
        QUIZ_PROMPT_CROSS.format(
            chapter=topic.strip() or "全课程",
            count=count,
            difficulty=difficulty,
            context=context,
        )
    )
    text = resp.content if isinstance(resp.content, str) else str(resp.content)
    data = _extract_json(text)
    if not data or not data.get("questions"):
        # 结构化失败时退回纯文本，至少让题目内容可见
        return text

    quiz = _normalize_quiz(data, topic.strip() or "全课程", difficulty)
    if not quiz["questions"]:
        return "（题目结构化失败，换个主题再试）"
    quiz["citations"] = citations
    quiz["topic"] = topic.strip()
    # 只把「给模型看的引导语」留在正文，题目数据走 QUIZ_MARKER 交给前端渲染卡片
    return (
        f"已生成 {len(quiz['questions'])} 道练习题，卡片已展示给学生。"
        "请用一两句话引导他作答，不要重复题目内容。"
        + QUIZ_MARKER
        + json.dumps(quiz, ensure_ascii=False)
    )


SUMMARY_TOOLS = [
    list_all_courses,
    search_all_courses,
    search_my_notes,
    get_my_profile,
    get_course_outline,
    generate_quiz,
]
SUMMARY_TOOL_REGISTRY = {t.name: t for t in SUMMARY_TOOLS}
