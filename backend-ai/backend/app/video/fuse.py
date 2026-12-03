"""节点融合：合并过度切分、把 PPT 文本与讲解字幕对齐、LLM 结构化。

三层证据：
  ① PPT 文本（OCR）→ 骨架：定义、条件、术语   ← 最权威
  ② 讲解字幕（ASR）→ flesh：解释、例子、强调   ← 补充
  ③ LLM → 结构化总结 + 关键点 + 术语表

关于「过度切分」：同页 PPT 的逐条动画会让画面变化量超过场景阈值，
被误判为多次切换（实测一个 17 分钟视频检出 16 段，但其中 #04~#10 七段
其实是同一页）。因为 PPT 标题就是知识点身份，按标题合并相邻段即可还原
真实的知识点粒度（合并后 8 个，与「知识总览」页列出的结构完全吻合）。
"""
from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field, asdict
from typing import Any

from ..agent.llm import get_chat_model

STRUCTURE_PROMPT = """你是课程助教。下面给你一个视频片段的两份材料：

【PPT 原文】（幻灯片上写的文字，是最权威的内容）
{slide_text}

【老师讲解】（语音转写，老师的口头补充与例子）
{narration}

请把这个片段整理成结构化知识点。

要求：
1. title：一句话概括这个知识点的标题（PPT 有标题就用 PPT 的）
   **PPT 原文是 OCR 识别结果，可能有错字**（实测见过「进积的织式」「讲积的织书」「DCR」
   这类）。标题请**按语义修正**成正确的中文，不要照抄错字；无法确定时宁可概括成通顺短语，
   也不要保留识别乱码。
2. summary：2-3 句话讲清这个知识点，面向学生
3. key_points：3-5 条关键点，每条是一个完整句子
4. terms：术语表，把 PPT 里**明确给出定义**的概念都收进来（通常 2-5 个），
   形如 [{{"term":"互斥条件","meaning":"只有对必须互斥使用的资源的争夺才会导致死锁"}}]。
   例如某页讲了「死锁/饥饿/死循环」三个概念的定义，就应输出三条术语；
   只有确实没有任何带定义的概念时才用空数组
5. slide_points：PPT 上写了什么（保留原文表述，这里的错字可以保留）
6. teacher_additions：老师额外讲了什么（例子、强调、延伸）；如果老师没讲额外内容就空数组

**重要**：teacher_additions 只放「PPT 上没写、但有知识价值」的内容。
寒暄、过渡语、复述 PPT 原话都不算，例如「各位同学大家好」「在这个小节中」
「我们接下来看」这类一律不要收录。宁可留空数组，也不要凑数。

只输出 JSON，格式：
{{
  "title": "...",
  "summary": "...",
  "key_points": ["...", "..."],
  "terms": [{{"term": "...", "meaning": "..."}}],
  "slide_points": ["..."],
  "teacher_additions": ["..."]
}}"""


@dataclass
class VideoNode:
    """一个知识点节点的完整内容。"""

    index: int
    start: float
    end: float
    frame_path: str = ""
    slide_text: str = ""
    narration: str = ""
    title: str = ""
    summary: str = ""
    key_points: list[str] = field(default_factory=list)
    terms: list[dict] = field(default_factory=list)
    slide_points: list[str] = field(default_factory=list)
    teacher_additions: list[str] = field(default_factory=list)
    ocr_confidence: float = 0.0
    merged_from: list[int] = field(default_factory=list)
    # 结构化是否真的成功。False = 走了降级分支（LLM 报错 或 返回不可解析）。
    # 调用方**必须**检查它：早期版本只写一句「[结构化失败: ...]」的文案就继续往下走，
    # 导致 LLM 网关挂掉时整门课没有总结、而资产状态仍被标成 READY。
    structure_ok: bool = True
    # 结构化失败的具体原因（成功时为空），便于排查与统计
    structure_error: str = ""

    @property
    def duration(self) -> float:
        return round(self.end - self.start, 2)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["duration"] = self.duration
        return d


def _extract_json(text: str) -> dict | None:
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


def _lines(slide_text: str) -> list[str]:
    return [ln.strip() for ln in (slide_text or "").split("\n") if ln.strip()]


# 程序代码行的特征（括号、分号、赋值等），标题不会长这样
_CODE_LIKE = re.compile(r"[(){}[\];=<>]|/\*|//|\bwhile\b|\bfor\b|\bif\b")


def ocr_title(slide_text: str) -> str:
    """从 PPT 文本里猜标题。

    不能简单取首行：幻灯片若以代码或图示标注开头（例如「有产品」「full」「P」），
    首行就不是标题。这里优先选「像标题的行」——长度适中且不含代码语法。
    """
    lines = _lines(slide_text)
    if not lines:
        return "未命名知识点"
    for ln in lines[:5]:
        if _CODE_LIKE.search(ln):
            continue
        if 4 <= len(ln) <= 30:
            return ln
    for ln in lines[:5]:
        if _CODE_LIKE.search(ln):
            continue
        if 2 <= len(ln) <= 40:
            return ln
    return lines[0][:30]


def _normalize_title(title: str) -> str:
    """标题归一化，用于判断是否同一知识点。"""
    return re.sub(r"[\s·、,，.。:：;；\-—_]+", "", title or "").lower()


def _titles_mergeable(a: str, b: str) -> bool:
    """两个标题是否指向同一知识点。

    判据：完全相等，或存在 ≥4 字的包含关系
    （动画半截揭示时，早期标题常是完整标题的前缀）。
    """
    if not a or not b:
        return False
    if a == b:
        return True
    if len(a) >= 4 and len(b) >= 4 and (a in b or b in a):
        return True
    return False


def _line_overlap(a: str, b: str) -> float:
    """两段 PPT 文本的行重合率（相对较少的那一方）。

    同一页动画逐步揭示时，早期内容是后期内容的子集，
    所以用「重合行数 / 较少行数」衡量，而不是 Jaccard。
    """
    la = {ln for ln in _lines(a) if len(ln) >= 2}
    lb = {ln for ln in _lines(b) if len(ln) >= 2}
    if not la or not lb:
        return 0.0
    inter = len(la & lb)
    return inter / min(len(la), len(lb))


def _slides_mergeable(a: str, b: str) -> bool:
    """两页内容是否高度重叠（同一页的不同揭示状态）。"""
    if _line_overlap(a, b) >= 0.8:
        # 行数太少时容易误判（比如都只有一行页码），要求至少 3 行重叠
        la, lb = len(_lines(a)), len(_lines(b))
        return min(la, lb) >= 3
    return False


def merge_similar_nodes(nodes: list[VideoNode]) -> list[VideoNode]:
    """把相邻且标题相同的节点合并成一个知识点。

    这是对「场景检测过度切分」的修正：同页 PPT 的动画会被切成多段，
    但它们的标题相同，按标题合并即可还原真实粒度。
    """
    if not nodes:
        return []

    merged: list[VideoNode] = []
    for node in nodes:
        title_key = _normalize_title(ocr_title(node.slide_text))
        if merged:
            prev = merged[-1]
            prev_key = _normalize_title(ocr_title(prev.slide_text))
            # 多判据：标题等价 / 标题包含 / 页面内容高度重叠
            same_title = bool(title_key) and _titles_mergeable(title_key, prev_key)
            same_slide = _slides_mergeable(node.slide_text, prev.slide_text)
            if same_title or same_slide:
                # 合并进上一个节点
                prev.end = node.end
                prev.merged_from.append(node.index)
                # PPT 文本取更完整的那一份（行数多者信息量更大）
                if len(_lines(node.slide_text)) > len(_lines(prev.slide_text)):
                    prev.slide_text = node.slide_text
                    prev.frame_path = node.frame_path
                    prev.ocr_confidence = node.ocr_confidence
                # 讲解内容按时间顺序拼接
                if node.narration:
                    prev.narration = (prev.narration + "\n" + node.narration).strip()
                continue
        merged.append(node)

    # 重新编号
    for i, node in enumerate(merged):
        node.index = i
    return merged


async def structure_node(
    index: int,
    start: float,
    end: float,
    slide_text: str,
    narration: str,
    frame_path: str = "",
    ocr_confidence: float = 0.0,
    use_llm: bool = True,
) -> VideoNode:
    """把单个节点的三层证据融合成结构化内容。"""
    node = VideoNode(
        index=index,
        start=start,
        end=end,
        frame_path=frame_path,
        slide_text=slide_text,
        narration=narration,
        ocr_confidence=ocr_confidence,
    )

    if not use_llm:
        node.title = ocr_title(slide_text)
        node.summary = slide_text[:200]
        node.slide_points = _lines(slide_text)[:6]
        node.structure_ok = False  # 显式跳过 LLM 不算「结构化成功」
        return node

    data: dict | None = None
    err: str = ""
    # 重试：实测 LLM 网关偶发返回空/非 JSON（同一条 prompt 单独重跑就正常），
    # 一次偶发就让整门课解析作废代价太大（OCR+ASR 要十几分钟）。
    attempts = 2 if use_llm else 1
    for attempt in range(attempts):
        err = ""
        try:
            llm = get_chat_model(temperature=0.2, streaming=False)
            # 注意：必须 await，否则拿到的是协程对象，取 .content 会抛异常
            resp = await llm.ainvoke(
                STRUCTURE_PROMPT.format(
                    slide_text=slide_text or "（未能识别到文字）",
                    narration=narration or "（无语音内容）",
                )
            )
            text = resp.content if isinstance(resp.content, str) else str(resp.content)
            data = _extract_json(text)
            if not data:
                err = f"LLM 返回不可解析（非 JSON，前 80 字: {text[:80]!r}）"
        except Exception as exc:  # noqa: BLE001 - 单节点失败要能降级，但必须**记录**
            err = f"{type(exc).__name__}: {exc}"
        if data:
            break
        if attempt + 1 < attempts:
            await asyncio.sleep(1.5)  # 稍等再重试，避开瞬时抖动

    if not data:
        # 降级：保住 OCR/ASR 原始证据，但**明确标记失败**，让上层能统计与拦截。
        node.structure_ok = False
        node.structure_error = err
        node.title = node.title or ocr_title(slide_text)
        node.summary = node.summary or (f"[结构化失败] {err}" if err else "")
        node.slide_points = _lines(slide_text)[:6]
        return node

    node.title = str(data.get("title") or ocr_title(slide_text)).strip()
    node.summary = str(data.get("summary") or "").strip()
    node.key_points = [str(p).strip() for p in (data.get("key_points") or []) if str(p).strip()]
    node.terms = [t for t in (data.get("terms") or []) if isinstance(t, dict)]
    node.slide_points = [str(p).strip() for p in (data.get("slide_points") or []) if str(p).strip()]
    node.teacher_additions = [
        str(p).strip() for p in (data.get("teacher_additions") or []) if str(p).strip()
    ]
    if not node.slide_points:
        node.slide_points = _lines(slide_text)[:6]
    return node


async def structure_nodes_async(
    nodes: list[VideoNode],
    use_llm: bool = True,
    on_progress: Any = None,
) -> list[VideoNode]:
    """批量结构化（顺序调用，保证同一课程内风格一致）。

    on_progress: 可选回调 on_progress(index, total, node)，给长视频的进度反馈。
    """
    out: list[VideoNode] = []
    total = len(nodes)
    for i, n in enumerate(nodes):
        structured = await structure_node(
            index=n.index,
            start=n.start,
            end=n.end,
            slide_text=n.slide_text,
            narration=n.narration,
            frame_path=n.frame_path,
            ocr_confidence=n.ocr_confidence,
            use_llm=use_llm,
        )
        structured.merged_from = n.merged_from
        out.append(structured)
        if on_progress is not None:
            try:
                on_progress(i + 1, total, structured)
            except Exception:  # noqa: BLE001 - 进度回调失败不该中断解析
                pass
    return out


def structure_stats(nodes: list[VideoNode]) -> dict[str, Any]:
    """统计结构化成败，供上层决定「能不能标 READY」。"""
    total = len(nodes)
    failed = [n.index for n in nodes if not n.structure_ok]
    reasons = [n.structure_error for n in nodes if not n.structure_ok and n.structure_error]
    return {
        "total": total,
        "ok": total - len(failed),
        "failed": len(failed),
        "failed_indexes": failed,
        "reasons": reasons[:5],
    }
