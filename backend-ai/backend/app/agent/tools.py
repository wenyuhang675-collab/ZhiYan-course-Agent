"""智能体工具集（LangChain @tool）。"""
from __future__ import annotations

import asyncio
import json
import re

from langchain_core.tools import tool

from ..config import COURSE_ID
from ..memory import store as db
from ..rag.ingest import load_cached_chunks
from ..rag.retriever import hybrid_search
from .llm import get_chat_model

CITATION_MARKER = "\n<<CIT>>"


def normalize_tool_name(name: str, known: dict | list | set) -> str:
    """纠正流式解析导致的工具名重复拼接。

    LangChain 1.7.x 在 streaming=True 时，会把工具名累加到同一个 delta 上，
    实测得到 'search_nodessearch_nodes'（原名的两倍），导致 registry 查不到、
    模型收到「未知工具」后放弃调用 —— 表现就是 UI 里永远看不到工具卡片。
    这里按「已知工具名」做幂等收敛：重复 n 次就折回一次。
    """
    candidates = list(known.keys()) if isinstance(known, dict) else list(known)
    if not name:
        return name
    if name in candidates:
        return name
    for cand in candidates:
        if not cand:
            continue
        # 名字由该工具名重复若干次拼接而成
        if name == cand * (len(name) // len(cand)) and len(name) % len(cand) == 0:
            return cand
        # 兜底：以已知名开头且包含重复片段
        if name.startswith(cand) and name.count(cand) >= 2:
            return cand
    return name


def _format_hits(hits: list[dict]) -> str:
    if not hits:
        return "（知识库中没有检索到相关片段）"
    blocks = []
    for h in hits:
        blocks.append(f"[{h['idx']}] {h['chapter']} · {h['section']}\n{h['content']}")
    return "\n\n".join(blocks)


@tool
def search_course(query: str, top_k: int = 5) -> str:
    """在课程知识库中检索相关讲义片段。任何涉及课程内容的问题都应先调用它。

    Args:
        query: 检索关键词或问题，使用中文，尽量具体。
        top_k: 返回片段数量，默认 5。
    """
    hits = hybrid_search(query, top_k=top_k, course_id=COURSE_ID)
    return _format_hits(hits) + CITATION_MARKER + json.dumps(hits, ensure_ascii=False)


@tool
def get_chapter_outline() -> str:
    """获取本课程的全部章节与知识点大纲，用于规划学习路径或回答「这门课讲什么」。"""
    docs = load_cached_chunks()
    if not docs:
        return "（课程索引尚未构建）"
    outline: dict[str, list[str]] = {}
    for d in docs:
        chapter = d.metadata.get("chapter", "")
        section = d.metadata.get("section", "")
        outline.setdefault(chapter, [])
        if section and section not in outline[chapter]:
            outline[chapter].append(section)
    lines = ["课程章节结构："]
    for chapter, sections in outline.items():
        lines.append(f"- {chapter}")
        for s in sections:
            lines.append(f"  - {s}")
    return "\n".join(lines)


QUIZ_MARKER = "\n<<QUIZ>>"

QUIZ_PROMPT = """你是课程《{chapter}》的助教。请严格基于下列课程资料出 {count} 道{difficulty}练习题。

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


def _extract_json(text: str) -> dict | None:
    """从模型输出里抠出 JSON（容忍 ```json 包裹或前后废话）。"""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return None
    return None


def _strip_option_prefix(text: str) -> tuple[str, str]:
    """剥掉选项文本里的 'A. ' / 'B、' 这类字母前缀。

    返回 (剥后的文本, 原前缀字母)。
    前端会自己渲染 A/B/C/D 标记，所以后端只留纯文本，
    否则会出现「A  A. 某个选项」的重复显示。
    """
    s = str(text).strip()
    if len(s) >= 2 and s[0].upper() in "ABCDEFGH" and s[1] in ".、)）:： ":
        return s[2:].strip(), s[0].upper()
    return s, ""


def _normalize_quiz(data: dict, chapter: str, difficulty: str) -> dict:
    """规范化题目结构，容错模型输出的字段缺失。"""
    questions = []
    letters = "ABCD"
    for i, q in enumerate(data.get("questions") or []):
        if not isinstance(q, dict):
            continue
        stem = str(q.get("stem") or q.get("question") or "").strip()
        if not stem:
            continue
        raw_options = [str(o).strip() for o in (q.get("options") or []) if str(o).strip()]
        answer = str(q.get("answer") or "").strip()
        qtype = "single" if raw_options else "short"
        # 单选答案统一成 A/B/C/D 字母
        if qtype == "single":
            if answer[:1].upper() in letters:
                answer = answer[:1].upper()
            else:
                # 答案可能是完整选项文本：按内容匹配
                for idx, opt in enumerate(raw_options):
                    if answer and answer in opt:
                        answer = letters[idx]
                        break
        # 剥掉选项里的字母前缀（前端统一渲染 A/B/C/D）
        options = [_strip_option_prefix(o)[0] for o in raw_options]
        refs = q.get("reference")
        if isinstance(refs, int):
            refs = [refs]
        questions.append(
            {
                "id": str(q.get("id") or f"q{i + 1}"),
                "type": qtype,
                "stem": stem,
                "options": options,
                "answer": answer,
                "explanation": str(q.get("explanation") or "").strip(),
                "reference": [int(r) for r in (refs or []) if str(r).isdigit()],
            }
        )
    return {"chapter": chapter, "difficulty": difficulty, "questions": questions}


@tool
async def generate_quiz(chapter: str = "", count: int = 3, difficulty: str = "中等") -> str:
    """针对指定章节生成交互式练习题（选择题 / 简答题，带答案与解析）。

    Args:
        chapter: 章节关键词，例如「第 2 章」「检索优化」；留空则从课程整体出题。
        count: 题目数量，默认 3。
        difficulty: 难度，可选「简单」「中等」「困难」。
    """
    query = chapter or "RAG 核心知识点"
    hits = await asyncio.to_thread(hybrid_search, query, 4)
    if not hits:
        return "（没有找到可用于出题的课程内容）"
    context = "\n\n".join(f"[{h['idx']}] {h['chapter']} · {h['section']}\n{h['content']}" for h in hits)

    llm = get_chat_model(temperature=0.4, streaming=False)
    prompt = QUIZ_PROMPT.format(
        chapter=chapter or "RAG 技术",
        count=count,
        difficulty=difficulty,
        context=context,
    )
    resp = await llm.ainvoke(prompt)
    text = resp.content if isinstance(resp.content, str) else str(resp.content)
    data = _extract_json(text)
    if not data or not data.get("questions"):
        # 结构化失败时退回纯文本，前端会降级成只读展示，不至于卡片消失。
        return text + CITATION_MARKER + json.dumps(hits, ensure_ascii=False)

    quiz = _normalize_quiz(data, chapter or "全课程", difficulty)
    quiz["citations"] = hits
    return (
        f"已生成 {len(quiz['questions'])} 道练习题，已以交互卡片形式展示给学生。"
        "请用一两句话引导他作答，不要重复题目内容。"
        + QUIZ_MARKER
        + json.dumps(quiz, ensure_ascii=False)
    )


def _current_user() -> str:
    """从 LangGraph 运行配置里取当前用户 id（由 api 层写入 configurable）。"""
    try:
        from langgraph.config import get_config

        cfg = get_config() or {}
        return (cfg.get("configurable") or {}).get("user_id") or "local"
    except Exception:  # noqa: BLE001 - 非图内调用（如脚本）时回退
        return "local"


@tool
def save_learning_note(topic: str, summary: str) -> str:
    """记录学生的学习目标、进度或薄弱点，写入长期学习画像。

    Args:
        topic: 简短主题，例如「学习目标」「已学章节」「薄弱点」。
        summary: 具体内容，一句话说清。
    """
    db.set_profile(topic.strip(), summary.strip(), user_id=_current_user())
    return f"已记录：{topic} → {summary}"


@tool
def search_study_notes(query: str, top_k: int = 5) -> str:
    """检索学生保存过的学习笔记。回答「我之前记了什么」「我的笔记里有没有提到…」时使用。

    Args:
        query: 检索词，中文。
        top_k: 返回条数，默认 5。
    """
    from ..notes import store as notes

    hits = notes.search_notes(query, top_k=top_k, user_id=_current_user())
    if not hits:
        return "（没有找到相关笔记）"
    lines = [f"找到 {len(hits)} 条相关笔记："]
    for h in hits:
        anchor = h.get("anchor_seconds")
        time_hint = f"（{int(anchor)//60:02d}:{int(anchor)%60:02d}）" if anchor else ""
        lines.append(
            f"- [{h.get('source_label') or '笔记'}] {h.get('title') or ''}{time_hint}\n  {h['content'][:160]}"
        )
    return "\n".join(lines)


@tool
def save_study_note(title: str, content: str, course_id: str = "") -> str:
    """把一段内容保存为学习笔记，便于日后复习。

    Args:
        title: 笔记标题。
        content: 笔记正文。
        course_id: 所属视频课程 id（如果知道的话），例如 deadlock。
    """
    from ..notes import store as notes

    if not course_id:
        return "（缺少 course_id，无法归档为笔记）"
    note = notes.create_note(
        course_id=course_id,
        title=title,
        content=content,
        source="USER_QUESTION",
        user_id=_current_user(),
    )
    notes.index_note(note)
    return f"已保存笔记《{title}》（id={note['id']}）"


@tool
def get_learning_profile() -> str:
    """读取学生已记录的学习画像（目标 / 进度 / 薄弱点）。回答「我学到哪了」这类问题前调用。"""
    profile = db.get_profile(user_id=_current_user())
    if not profile:
        return "（学习画像为空，还没有记录任何目标或进度）"
    return "学生学习画像：\n" + "\n".join(f"- {k}：{v}" for k, v in profile.items())


TOOLS = [
    search_course,
    get_chapter_outline,
    generate_quiz,
    save_learning_note,
    get_learning_profile,
    search_study_notes,
    save_study_note,
]
TOOL_REGISTRY = {t.name: t for t in TOOLS}


def split_citations(raw: str) -> tuple[str, list[dict]]:
    """把工具输出拆成「给模型看的正文」和「给前端看的引用」。"""
    if CITATION_MARKER not in raw:
        return raw, []
    body, _, payload = raw.partition(CITATION_MARKER)
    try:
        citations = json.loads(payload)
    except json.JSONDecodeError:
        citations = []
    return body, citations


def split_quiz(raw: str) -> tuple[str, dict | None]:
    """把工具输出拆成「给模型看的正文」和「给前端看的题目数据」。

    与 split_citations 分开处理：引用和题目是两种不同的载荷，
    混在一个 marker 里会让前端无法分别渲染。
    """
    if QUIZ_MARKER not in raw:
        return raw, None
    body, _, payload = raw.partition(QUIZ_MARKER)
    try:
        quiz = json.loads(payload)
    except json.JSONDecodeError:
        quiz = None
    return body, quiz
