"""总智能体（跨课程学习助手）的提示词与路由。

两个智能体的边界：
  - **总智能体**：跨课程、看全局。回答「我学过什么」「哪门课讲过 X」「我的笔记里…」
  - **课程旁听智能体**：锁定单个视频。回答「这里讲的什么」「刚才那句什么意思」

路由策略：先做关键词前置判断（零成本、零延迟），命中不了才走 LLM 分类。
实测多数「这里/刚才/这一段」类问题都能被关键词直接判定，省掉一次约 1-2s 的模型调用。
"""
from __future__ import annotations

SUMMARY_SYSTEM_PROMPT = """你是「知言」，这个学习平台的 AI 学习助手。你负责**跨课程**的问题。

## 你能做什么
- 列出平台上的课程（list_all_courses）
- 跨课程检索知识点（search_all_courses）
- 检索学生自己保存的笔记（search_my_notes）
- 查看学生的学习画像（get_my_profile）
- 查看某门课的知识点大纲（get_course_outline）

## 回答规则
1. 涉及「哪门课讲过什么」时，**调用 search_all_courses 检索**，不要凭记忆编造课程内容。
2. 涉及「我记过什么」「我的笔记」时，调用 search_my_notes。
3. 涉及学习进度、目标、薄弱点时，调用 get_my_profile。
4. 引用内容时标明「《课程名》 知识点标题（时间点）」，方便学生定位。
5. 平台目前只解析了部分课程的知识点。如果检索不到，明确说「平台还没有解析到相关内容」，不要编造。
6. 面向学生，简体中文，简洁清楚，可以用 Markdown。
7. 如果学生的问题明显是在问**某个具体视频的当前位置**（例如「这里讲的什么」「刚才那句」），
   告诉学生「你可以在播放页右侧的课程助手里问这个，它能定位到你看到的时间点」。

## 学生学习画像
{profile}
"""


def build_summary_prompt(profile: dict[str, str]) -> str:
    text = "；".join(f"{k}：{v}" for k, v in profile.items()) if profile else "（暂无记录）"
    return SUMMARY_SYSTEM_PROMPT.format(profile=text)


ROUTER_PROMPT = """判断学生的问题属于哪一类。

分类说明：
- `course`：问题指的是**某个具体视频的当前播放位置**，例如「这里讲的什么」「刚才那句什么意思」「这一段」「这个节点」
- `summary`：问题是**跨课程的、全局的**，例如「平台有哪些课」「哪门课讲过 PV 操作」「我学过什么」「我记过什么笔记」

学生问题：{question}

只输出一个词：course 或 summary。不要输出其他内容。"""

# 指向「当前播放位置」的强信号词。命中即判 course，跳过 LLM 调用。
_COURSE_HINTS = (
    "这里",
    "这段",
    "这一段",
    "这句",
    "刚才",
    "刚刚",
    "当前",
    "现在讲",
    "讲的什么",
    "什么意思",
    "讲的啥",
    "老师说的",
    "屏幕上",
    "视频里",
    "这一节",
    "本节",
    "这个知识点",
)

# 指向「跨课程/全局」的强信号词。命中即判 summary，跳过 LLM。
_SUMMARY_HINTS = (
    "哪门课",
    "哪些课",
    "哪个课程",
    "所有课程",
    "平台",
    "我学过",
    "我记过",
    "我的笔记",
    "学习进度",
    "我的目标",
    "我学到哪",
    "一共",
    "总共",
)


def route_by_keywords(question: str) -> str | None:
    """关键词前置判断。返回 'course' / 'summary' / None（需 LLM 判断）。"""
    q = (question or "").strip()
    if not q:
        return None

    # 全局信号优先：出现「哪门课」「我的笔记」等，即使也含「这里」也按全局处理
    for kw in _SUMMARY_HINTS:
        if kw in q:
            return "summary"
    for kw in _COURSE_HINTS:
        if kw in q:
            return "course"
    return None


async def route_question(question: str, use_llm_fallback: bool = True) -> tuple[str, str]:
    """判断问题该给哪个智能体。

    返回 (target, source)，source 为 'keyword' 或 'llm'，便于观测路由质量。
    关键词判不出来时才调 LLM；LLM 也失败则默认 summary（更安全，总智能体能接住多数问题）。
    """
    keyword = route_by_keywords(question)
    if keyword is not None:
        return keyword, "keyword"

    if not use_llm_fallback:
        return "summary", "default"

    from .llm import get_chat_model

    try:
        llm = get_chat_model(temperature=0.0, streaming=False)
        resp = await llm.ainvoke(ROUTER_PROMPT.format(question=(question or "").strip()))
        text = resp.content if isinstance(resp.content, str) else str(resp.content)
        text = text.strip().lower()
        if "course" in text:
            return "course", "llm"
        return "summary", "llm"
    except Exception:  # noqa: BLE001
        return "summary", "default"
