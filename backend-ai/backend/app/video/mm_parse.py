"""多模态解析：用 qwen3-vl-plus 一次看完整个视频，产出结构化知识点。

与现有 OCR/ASR 管线的关系：

  现有管线：ffmpeg 切分 → 逐段抽帧 → OCR → ASR → LLM 结构化
            特点：本地、免费、但看不到图示关系；标题带切分偶有失误

  多模态：整段视频直接送模型 → 一次拿到带时间戳的结构化知识点
          特点：能理解画面语义与图示关系，但按 token 计费、依赖网络

  本模块设计成「可独立使用，也可与现有管线互补」：
    - 独立：analyze_course_video() 直接产出节点，可替代整条链路
    - 互补：把多模态的 visual_relations 回填到 OCR 管线的对应节点

实测（19 分钟 / 42MB）：上传 5~15s + 分析 37~49s。
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import mm

log = logging.getLogger("zhiyan.mm_parse")

# 方案一：一次输出全部节点（适合短视频）
NODES_PROMPT = """你是课程助教。请把这段课程视频整理成结构化知识点。

要求：
1. 按视频的**真实知识结构**划分，不要按固定时长硬切。一页 PPT 停留期间讲解的内容算一个知识点。
2. 每个知识点给出：
   - start / end：起止时间，格式 mm:ss
   - title：一句话标题（4~20 字，概括这一页/这一段教什么）
   - summary：2-3 句话讲清这个知识点
   - key_points：3 条关键点，每条不超过 25 字
   - slide_points：课件上写的内容，最多 4 条
   - teacher_additions：老师额外讲的例子/强调，最多 2 条
   - visual_relations：画面里的图示关系（文字识别无法获得），没有就填空字符串
3. 特别留意：画面里如果嵌了其他窗口（任务管理器、活动监视器、浏览器等），
   那是老师在演示，不要把窗口标题当成课件标题。

**严格精简**：宁可少而准，不要多而冗长。总结控制在 2 句以内。

只输出 JSON，不要 markdown 代码块，不要任何解释：
{"nodes":[{"start":"00:00","end":"02:30","title":"...","summary":"...",
"key_points":["..."],"slide_points":["..."],"teacher_additions":["..."],
"visual_relations":""}]}
"""

# 方案二：先出目录（极短），再逐段填充详细内容
OUTLINE_PROMPT = """你是课程助教。这段课程视频要切分成若干知识点。

**只输出目录，不要任何详细内容**。每个知识点只要两样：
- start / end：起止时间 mm:ss
- title：一句话标题（4~20 字）

按视频的真实知识结构划分（一页 PPT 停一段），不要按固定时长硬切。
通常 6~12 个知识点。

只输出 JSON：
{"nodes":[{"start":"00:00","end":"02:30","title":"..."}]}
"""

SEGMENT_PROMPT = """你是课程助教。请只补充视频中 {start} 到 {end} 这一段的详细内容，
这一段主题是「{title}」。

要求：
- summary：2-3 句话
- key_points：3-5 条关键点
- slide_points：课件上写的内容（原文）
- teacher_additions：老师额外讲的例子/强调（课件上没有的）
- visual_relations：画面里的图示关系（文字识别无法获得），没有就填空字符串

只输出 JSON：
{{"summary":"...","key_points":["..."],"slide_points":["..."],
"teacher_additions":["..."],"visual_relations":""}}
"""

# 视频超过这个时长，改用「先出目录 + 逐段填充」的两阶段策略
SEGMENT_MODE_THRESHOLD_SEC = float(__import__("os").getenv("MM_SEGMENT_THRESHOLD", "600"))


@dataclass
class ParsedNode:
    """多模态解析出的一个知识点。"""

    index: int
    start: float
    end: float
    title: str = ""
    summary: str = ""
    key_points: list[str] = field(default_factory=list)
    slide_points: list[str] = field(default_factory=list)
    teacher_additions: list[str] = field(default_factory=list)
    visual_relations: str = ""

    @property
    def duration(self) -> float:
        return round(self.end - self.start, 2)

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
            "visual_relations": self.visual_relations,
        }


@dataclass
class ParseResult:
    """一次整视频解析的结果。"""

    ok: bool
    nodes: list[ParsedNode] = field(default_factory=list)
    error: str = ""
    raw_text: str = ""
    model: str = ""
    upload_sec: float = 0.0
    analyze_sec: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def total_sec(self) -> float:
        return round(self.upload_sec + self.analyze_sec, 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "error": self.error,
            "node_count": len(self.nodes),
            "model": self.model,
            "upload_sec": round(self.upload_sec, 1),
            "analyze_sec": round(self.analyze_sec, 1),
            "total_sec": self.total_sec,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "nodes": [n.to_dict() for n in self.nodes],
        }


# ---------------------------------------------------------------- 解析工具


def _mmss_to_seconds(value: Any) -> float:
    """把 "02:30" / "1:02:30" / 150 / "150" 统一成秒。

    模型输出不稳定：可能是 mm:ss，也可能直接给秒数。
    """
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value or "").strip()
    if not s:
        return 0.0
    # 纯数字
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return float(s)
    parts = s.split(":")
    try:
        parts = [float(p) for p in parts]
    except ValueError:
        return 0.0
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    return 0.0


def _strip_code_fence(text: str) -> str:
    """去掉模型可能加的 ```json ... ``` 包裹。"""
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    return t.strip()


def parse_nodes_payload(text: str) -> list[ParsedNode]:
    """从模型输出里解析出节点列表（容忍输出被截断）。

    实测教训：19 分钟视频要求 8 个结构化节点时，2000 tokens 的 max_tokens
    远远不够——模型输出到第 2 个节点就被截断，JSON 不闭合。
    所以这里除了常规解析，还要能**救回已经完整的那些节点**。

    容错四层：
      1. 直接 json.loads
      2. 截取首尾大括号后 json.loads
      3. 输出被截断时，逐个对象扫描，救回完整节点
      4. 全失败返回空列表
    """
    cleaned = _strip_code_fence(text)

    data: Any = None
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                data = json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                pass

    raw_nodes: list[Any] = []
    if isinstance(data, dict) and isinstance(data.get("nodes"), list):
        raw_nodes = data["nodes"]
    else:
        # 第 3 层：截断救援——扫描所有形如 {...} 的完整对象
        raw_nodes = _salvage_objects(cleaned)
        if raw_nodes:
            log.warning("输出被截断，救回 %d 个完整节点", len(raw_nodes))

    out: list[ParsedNode] = []
    for i, item in enumerate(raw_nodes):
        if not isinstance(item, dict):
            continue
        start_s = _mmss_to_seconds(item.get("start"))
        end_s = _mmss_to_seconds(item.get("end"))
        if end_s <= start_s:
            log.warning(
                "节点 %s 时间戳异常 start=%r end=%r，跳过", i, item.get("start"), item.get("end")
            )
            continue
        out.append(
            ParsedNode(
                index=len(out),
                start=round(start_s, 2),
                end=round(end_s, 2),
                title=str(item.get("title") or "").strip(),
                summary=str(item.get("summary") or "").strip(),
                key_points=[str(x).strip() for x in (item.get("key_points") or []) if str(x).strip()],
                slide_points=[str(x).strip() for x in (item.get("slide_points") or []) if str(x).strip()],
                teacher_additions=[
                    str(x).strip() for x in (item.get("teacher_additions") or []) if str(x).strip()
                ],
                visual_relations=str(item.get("visual_relations") or "").strip(),
            )
        )
    return out


def _salvage_objects(text: str) -> list[dict]:
    """从截断的 JSON 文本里救出所有完整的 {...} 对象。

    用括号配平扫描（考虑字符串内的引号与转义），不用正则——
    正则在嵌套对象/字符串含括号时会出错。
    """
    found: list[dict] = []
    depth = 0
    in_str = False
    escape = False
    start_idx = -1

    for i, ch in enumerate(text):
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            continue

        if ch == '"':
            in_str = True
        elif ch == "{":
            if depth == 0:
                start_idx = i
            depth += 1
        elif ch == "}":
            if depth > 0:
                depth -= 1
                if depth == 0 and start_idx >= 0:
                    chunk = text[start_idx : i + 1]
                    try:
                        obj = json.loads(chunk)
                    except json.JSONDecodeError:
                        obj = None
                    # 只收「像节点」的对象（有 start/end/title 字段）
                    if isinstance(obj, dict) and obj.get("start") and obj.get("title"):
                        found.append(obj)
                    start_idx = -1
    return found


# ---------------------------------------------------------------- 主入口


def _probe_duration(video_path: str | Path) -> float:
    """读视频时长；失败返回 0（此时按短视频处理）。"""
    try:
        from .pipeline import probe_duration

        return float(probe_duration(video_path))
    except Exception:  # noqa: BLE001
        return 0.0


def _analyze_one_shot(
    client: "mm.DashScopeVideoClient",
    video_path: str | Path,
    prompt: str,
    fps: float | None,
) -> tuple[list[ParsedNode], "mm.AnalysisResult"]:
    """一次调用拿到全部节点（短视频策略）。"""
    result = client.analyze(video_path, prompt, fps=fps)
    return parse_nodes_payload(result.content), result


def _analyze_two_stage(
    client: "mm.DashScopeVideoClient",
    video_path: str | Path,
    fps: float | None,
) -> tuple[list[ParsedNode], "mm.AnalysisResult", str]:
    """两阶段策略：先出目录（短输出），再逐段填充详细内容。

    为什么要这样：实测 19 分钟视频要求 8 个结构化节点时，即使 max_tokens=8192，
    完整 JSON 也会超长被截断（每节点约 400 tokens，8 个就 3200+，
    加上模型啰嗦的表述很容易破万）。

    拆分后每次调用的输出都只有几百 tokens，绝不会截断。
    代价：N+1 次调用，但因为视频已上传（缓存 oss://），
    后续调用不重新上传，单次分析仍只需十几到几十秒。

    返回 (nodes, 首次调用结果, 错误信息)
    """
    # --- 阶段 1：目录 ---
    outline_res = client.analyze(video_path, OUTLINE_PROMPT, fps=fps)
    skeleton = parse_nodes_payload(outline_res.content)
    if not skeleton:
        return [], outline_res, f"目录阶段解析失败（输出 {outline_res.output_tokens} tokens）"

    log.info("目录阶段拿到 %d 个知识点，开始逐段填充", len(skeleton))

    # --- 阶段 2：逐段填充 ---
    detail_prompt = (
        "请只分析这个视频的 {s} 到 {e} 这一段，主题是「{t}」。\n"
        "输出 JSON：{{\"summary\":\"...\",\"key_points\":[\"...\"],"
        "\"slide_points\":[\"...\"],\"teacher_additions\":[\"...\"],"
        "\"visual_relations\":\"\"}}\n"
        "要求：summary 2-3 句；key_points 3-5 条；slide_points 课件原文；"
        "teacher_additions 只要课件上没有的；visual_relations 描述图示关系，没有填空字符串。"
    )

    filled: list[ParsedNode] = []
    for i, sk in enumerate(skeleton):
        p = detail_prompt.format(
            s=_fmt_mmss(sk.start), e=_fmt_mmss(sk.end), t=sk.title
        )
        try:
            r = client.analyze(video_path, p, fps=fps)
        except mm.MultimodalError as exc:
            log.warning("第 %d 段填充失败：%s，仅保留目录信息", i, exc)
            filled.append(sk)
            continue

        detail = _parse_detail(r.content)
        if not detail:
            log.warning("第 %d 段输出解析失败，仅保留目录信息", i)
            filled.append(sk)
            continue

        filled.append(
            ParsedNode(
                index=sk.index,
                start=sk.start,
                end=sk.end,
                title=sk.title,
                summary=detail.get("summary", ""),
                key_points=detail.get("key_points", []),
                slide_points=detail.get("slide_points", []),
                teacher_additions=detail.get("teacher_additions", []),
                visual_relations=detail.get("visual_relations", ""),
            )
        )

    return filled, outline_res, ""


def _fmt_mmss(seconds: float) -> str:
    s = int(max(0, seconds))
    return f"{s // 60:02d}:{s % 60:02d}"


def _parse_detail(text: str) -> dict[str, Any] | None:
    """解析单段填充的输出（不是 nodes 数组，是单个对象）。"""
    cleaned = _strip_code_fence(text)
    try:
        obj = json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end <= start:
            return None
        try:
            obj = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError:
            return None
    if not isinstance(obj, dict):
        return None
    return {
        "summary": str(obj.get("summary") or "").strip(),
        "key_points": [str(x).strip() for x in (obj.get("key_points") or []) if str(x).strip()],
        "slide_points": [str(x).strip() for x in (obj.get("slide_points") or []) if str(x).strip()],
        "teacher_additions": [
            str(x).strip() for x in (obj.get("teacher_additions") or []) if str(x).strip()
        ],
        "visual_relations": str(obj.get("visual_relations") or "").strip(),
    }


def analyze_course_video(
    video_path: str | Path,
    *,
    prompt: str | None = None,
    fps: float | None = None,
    on_progress: Any = None,
) -> ParseResult:
    """整段视频 → 结构化知识点（同步，阻塞调用）。

    自动选择策略：
      - 视频 ≤ SEGMENT_MODE_THRESHOLD_SEC（默认 600 秒）：一次调用出全部节点
      - 更长：先出目录再逐段填充，避免输出被截断

    on_progress: 可选回调 on_progress(done, total, message)，用于长视频进度反馈。

    实测：19 分钟视频走两阶段约 2~4 分钟；短视频一次调用约 40 秒。
    失败不抛异常，返回 ok=False，由调用方决定是否降级到 OCR/ASR 管线。
    """
    if not mm.is_available():
        return ParseResult(
            ok=False,
            error="多模态未启用（缺 DASHSCOPE_API_KEY 或 MULTIMODAL_ENABLED=false）",
        )

    duration = _probe_duration(video_path)
    use_two_stage = duration > SEGMENT_MODE_THRESHOLD_SEC
    log.info(
        "多模态解析开始：时长 %.0fs，策略=%s",
        duration, "两阶段" if use_two_stage else "一次调用",
    )

    client = mm.get_client()

    try:
        if use_two_stage and prompt is None:
            if on_progress:
                on_progress(0, 1, "生成知识点目录…")
            nodes, first, err = _analyze_two_stage(client, video_path, fps)
            if err:
                return ParseResult(
                    ok=False,
                    error=err,
                    raw_text=first.content[:2000],
                    model=first.model,
                    upload_sec=first.upload_sec,
                    analyze_sec=first.duration_sec,
                    input_tokens=first.input_tokens,
                    output_tokens=first.output_tokens,
                )
            total_analyze = first.duration_sec  # 粗略值，不含后续调用
            return ParseResult(
                ok=True,
                nodes=nodes,
                raw_text=first.content,
                model=first.model,
                upload_sec=first.upload_sec,
                analyze_sec=total_analyze,
                input_tokens=first.input_tokens,
                output_tokens=first.output_tokens,
            )

        # 一次调用策略
        result = client.analyze(video_path, prompt or NODES_PROMPT, fps=fps)
        nodes = parse_nodes_payload(result.content)

        if not nodes:
            return ParseResult(
                ok=False,
                error=(
                    f"模型输出无法解析为知识点（输出 {result.output_tokens} tokens，"
                    "可能是 JSON 不完整或被截断）"
                ),
                raw_text=result.content[:2000],
                model=result.model,
                upload_sec=result.upload_sec,
                analyze_sec=result.duration_sec,
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
            )

        log.info(
            "多模态解析成功：%d 个知识点，上传 %.1fs / 分析 %.1fs",
            len(nodes), result.upload_sec, result.duration_sec,
        )
        return ParseResult(
            ok=True,
            nodes=nodes,
            raw_text=result.content,
            model=result.model,
            upload_sec=result.upload_sec,
            analyze_sec=result.duration_sec,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
        )

    except mm.MultimodalError as exc:
        log.error("多模态解析失败: %s", exc)
        return ParseResult(ok=False, error=str(exc))
    except Exception as exc:  # noqa: BLE001
        log.exception("多模态解析异常")
        return ParseResult(ok=False, error=f"{type(exc).__name__}: {exc}")


def merge_visual_relations(
    ocr_nodes: list[dict[str, Any]],
    mm_nodes: list[ParsedNode],
) -> int:
    """把多模态拿到的「图示关系」按时间重叠回填给 OCR 管线的节点。

    现有 OCR 管线看不到图示关系（OCR 只能认字），这里按时间区间重叠度
    找最匹配的多模态节点，把 visual_relations 补进去。

    返回成功回填的节点数。
    """
    filled = 0
    for node in ocr_nodes:
        s, e = float(node.get("start") or 0), float(node.get("end") or 0)
        if e <= s:
            continue
        best, best_overlap = None, 0.0
        for mmn in mm_nodes:
            overlap = min(e, mmn.end) - max(s, mmn.start)
            if overlap > best_overlap:
                best, best_overlap = mmn, overlap
        if best and best_overlap > 0 and best.visual_relations:
            node["visual_relations"] = best.visual_relations
            filled += 1
    return filled
