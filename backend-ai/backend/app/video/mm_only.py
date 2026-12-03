"""纯替换方案：用云端多模态完全替代本地 OCR/ASR 管线。

与「融合」的区别：
  融合   —— 保留本地管线，多模态只补 visual_relations
  纯替换 —— 本地管线完全不跑，多模态一次产出所有字段

前提（已实测验证 2026-12-03）：
  - 一次调用可以输出全部 7 个字段
  - 关键：提示词要求输出**顶层数组**而非 {"nodes":[...]}，否则容易截断
  - 8 个节点约 2500 output_tokens，8192 上限够用
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from . import mm
from .mm_parse import _mmss_to_seconds, _strip_code_fence

log = logging.getLogger("zhiyan.mm_only")


@dataclass
class FullNode:
    """纯替换模式下的一个知识点（字段与 video_nodes 完全对齐）。"""

    index: int
    start: float
    end: float
    title: str = ""
    summary: str = ""
    key_points: list[str] = field(default_factory=list)
    slide_points: list[str] = field(default_factory=list)
    teacher_additions: list[str] = field(default_factory=list)
    terms: list[dict] = field(default_factory=list)
    visual_relations: str = ""

    @property
    def duration(self) -> float:
        return round(self.end - self.start, 2)

    @property
    def slide_text(self) -> str:
        """兼容 video_nodes 的 slide_text 字段（拼成一段文本）。"""
        return "\n".join(self.slide_points)

    @property
    def narration(self) -> str:
        """兼容 video_nodes 的 narration 字段。

        注意：纯替换模式下**没有真实讲解原文**——多模态只给老师补充要点，
        不是逐字转写。这是与本地 ASR 的核心差异。
        """
        return "\n".join(self.teacher_additions)

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "start": self.start,
            "end": self.end,
            "duration": self.duration,
            "title": self.title,
            "summary": self.summary,
            "key_points": self.key_points,
            "slide_points": self.slide_points,
            "teacher_additions": self.teacher_additions,
            "terms": self.terms,
            "visual_relations": self.visual_relations,
            "slide_text": self.slide_text,
            "narration": self.narration,
        }


@dataclass
class FullParseResult:
    ok: bool
    nodes: list[FullNode] = field(default_factory=list)
    error: str = ""
    raw_text: str = ""
    model: str = ""
    upload_sec: float = 0.0
    analyze_sec: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    json_complete: bool = False

    @property
    def total_sec(self) -> float:
        return round(self.upload_sec + self.analyze_sec, 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "error": self.error,
            "node_count": len(self.nodes),
            "json_complete": self.json_complete,
            "model": self.model,
            "upload_sec": round(self.upload_sec, 1),
            "analyze_sec": round(self.analyze_sec, 1),
            "total_sec": self.total_sec,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "nodes": [n.to_dict() for n in self.nodes],
        }


# ---------------------------------------------------------------- 提示词

# 关键设计（实测得出）：
#   1. 要求输出**顶层数组**，不是 {"nodes":[...]}
#      —— 嵌套一层的对象更容易在深拷贝时被截断
#   2. 每个字段显式给数量上限
#   3. 明确「严格精简」+ 字数限制
FULL_PROMPT = """把这段课程视频整理成知识点。每个知识点必须含 8 个字段：

- start, end     起止时间，格式 mm:ss
- title          标题，4~20 字
- summary        2 句话概括
- key_points     3 条关键点
- slide_points   3 条，课件上写的原文
- teacher_additions  2 条，老师额外讲的（课件上没有的）
- terms          3 个术语，形如 {{"term":"PCB","meaning":"进程控制块"}}
- visual_relations   画面里的图示关系（文字识别得不到的），没有就填空字符串

**时间覆盖要求（极其重要）**：
- 第一个知识点必须从 00:00 开始
- 最后一个知识点必须覆盖到视频**结尾**（不能提前结束）
- 相邻知识点必须首尾相接，不能留空档
- 案例：19 分钟的视频，最后一个节点的 end 必须是 "19:04" 左右，
  不能只写到 "14:50" 就结束

严格限制：
- 8 个知识点
- 每条内容不超过 25 字
- 按视频真实知识结构切分，一页 PPT 停一段

只输出 JSON 数组，不要外层对象，不要 markdown 代码块：
[{{"start":"00:00","end":"01:30","title":"...","summary":"...",
"key_points":["..."],"slide_points":["..."],"teacher_additions":["..."],
"terms":[{{"term":"...","meaning":"..."}}],"visual_relations":""}}]
"""


def _parse_full_nodes(text: str) -> tuple[list[FullNode], bool]:
    """解析全字段输出。返回 (节点列表, JSON 是否完整)。"""
    cleaned = _strip_code_fence(text).strip()

    data: Any = None
    complete = False
    try:
        data = __import__("json").loads(cleaned)
        complete = True
    except Exception:
        # 尝试截取数组或对象
        a, b = cleaned.find("["), cleaned.rfind("]")
        if a != -1 and b > a:
            try:
                data = __import__("json").loads(cleaned[a : b + 1])
                complete = True
            except Exception:
                data = None
        if data is None:
            o1, o2 = cleaned.find("{"), cleaned.rfind("}")
            if o1 != -1 and o2 > o1:
                try:
                    data = __import__("json").loads(cleaned[o1 : o2 + 1])
                except Exception:
                    data = None

    # 统一成节点列表
    items: list[Any] = []
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        items = data.get("nodes") or []

    out: list[FullNode] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        s = _mmss_to_seconds(item.get("start"))
        e = _mmss_to_seconds(item.get("end"))
        if e <= s:
            continue
        terms = []
        for t in item.get("terms") or []:
            if isinstance(t, dict) and t.get("term"):
                terms.append({"term": str(t["term"]).strip(),
                              "meaning": str(t.get("meaning") or "").strip()})
        out.append(
            FullNode(
                index=len(out),
                start=round(s, 2),
                end=round(e, 2),
                title=str(item.get("title") or "").strip(),
                summary=str(item.get("summary") or "").strip(),
                key_points=[str(x).strip() for x in (item.get("key_points") or []) if str(x).strip()],
                slide_points=[str(x).strip() for x in (item.get("slide_points") or []) if str(x).strip()],
                teacher_additions=[
                    str(x).strip() for x in (item.get("teacher_additions") or []) if str(x).strip()
                ],
                terms=terms,
                visual_relations=str(item.get("visual_relations") or "").strip(),
            )
        )
    return out, complete


def _fix_timeline(nodes: list[FullNode], video_duration: float) -> list[FullNode]:
    """兜底修复时间轴：补全首尾、填补空洞。

    实测问题：模型常常只写到视频 78% 就结束，后面的内容被漏掉。
    这里做三件事：
      1. 首节点起点强制归零
      2. 末节点终点拉到视频结尾（如果差得不多，说明是同一段没说完）
      3. 相邻节点之间的空洞并入前一个节点（而不是凭空造新节点）
    """
    if not nodes:
        return nodes

    # 1) 首起点归零
    if nodes[0].start > 0.5:
        nodes[0].start = 0.0

    # 2) 末终点补到结尾（只在差距合理时，避免把一个 10 分钟的视频硬拉长）
    last = nodes[-1]
    if video_duration > 0 and last.end < video_duration:
        shortfall = video_duration - last.end
        # 差距小于视频总长的 35% 时认为是「最后一段没说完」，直接补齐
        if shortfall / video_duration <= 0.35:
            log.info("末节点终点从 %.0fs 补到 %.0fs（差 %.0fs）", last.end, video_duration, shortfall)
            last.end = round(video_duration, 2)

    # 3) 填补中间空洞（并入前一个节点）
    for i in range(1, len(nodes)):
        prev, cur = nodes[i - 1], nodes[i]
        if cur.start > prev.end + 1:
            gap = cur.start - prev.end
            log.info("节点间空洞 %.0fs，并入前一个节点", gap)
            prev.end = cur.start

    return nodes


def parse_video_cloud(
    video_path: str,
    on_progress: Any = None,
) -> FullParseResult:
    """用云端多模态完全解析视频（不跑本地 OCR/ASR）。

    实测（19 分钟 / 42MB）：
      上传 5s + 分析 25~60s = 30~65 秒
      对比本地管线约 420 秒，快 7~14 倍

    代价：没有逐字讲解原文（narration），只有老师补充要点。
    """
    if not mm.is_available():
        # 降级提示写清楚：调用方应回退到本地管线
        return FullParseResult(
            ok=False,
            error="多模态未启用（缺 DASHSCOPE_API_KEY）。请回退到本地 OCR/ASR 管线。",
        )

    if on_progress:
        on_progress(0, 1, "上传视频到云端…")

    client = mm.get_client()
    try:
        r = client.analyze(video_path, FULL_PROMPT)
    except mm.MultimodalError as exc:
        log.error("云端解析失败: %s", exc)
        return FullParseResult(ok=False, error=str(exc))

    if on_progress:
        on_progress(0, 1, "解析模型输出…")

    nodes, complete = _parse_full_nodes(r.content)

    # 兜底修复时间轴覆盖
    if nodes:
        try:
            from .pipeline import probe_duration

            dur = float(probe_duration(video_path))
            nodes = _fix_timeline(nodes, dur)
        except Exception:  # noqa: BLE001
            log.warning("读视频时长失败，跳过时间轴修复")

    if not nodes:
        return FullParseResult(
            ok=False,
            error=f"输出无法解析（{r.output_tokens} tokens，长度 {len(r.content)}）",
            raw_text=r.content[:2000],
            model=r.model,
            upload_sec=r.upload_sec,
            analyze_sec=r.duration_sec,
            input_tokens=r.input_tokens,
            output_tokens=r.output_tokens,
        )

    if not complete:
        log.warning("JSON 不完整，但救回 %d 个节点", len(nodes))

    log.info(
        "云端解析完成：%d 个知识点，上传 %.1fs / 分析 %.1fs，JSON 完整=%s",
        len(nodes), r.upload_sec, r.duration_sec, complete,
    )
    return FullParseResult(
        ok=True,
        nodes=nodes,
        raw_text=r.content,
        model=r.model,
        upload_sec=r.upload_sec,
        analyze_sec=r.duration_sec,
        input_tokens=r.input_tokens,
        output_tokens=r.output_tokens,
        json_complete=complete,
    )
