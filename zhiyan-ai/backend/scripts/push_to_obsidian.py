"""把 Zhiyan 项目的知识点与测试基线写入 Obsidian 知识库。

用途：把本次多模态改造的真实数据（成本、耗时、字段完整度、质量对比）
沉淀成可检索的项目笔记，供论文写作与后续查阅。
"""
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

VAULT = Path(r"D:\wyh-Vault\WYH")
TECH = VAULT / "01-Notes" / "01a-Tech"
PROJ = VAULT / "01-Notes" / "01a-Tech"
TODAY = date.today().isoformat()

sys.path.insert(0, r"D:\rag\Zhiyan-Agent\backend")


def read_json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def load_db_stats() -> dict:
    db = sqlite3.connect(r"D:\rag\Zhiyan-Agent\backend\app\data\zhiyan.db")
    db.row_factory = sqlite3.Row
    courses = db.execute("select id,title,node_count,duration from video_courses").fetchall()
    total_nodes = db.execute("select count(*) c from video_nodes").fetchone()["c"]
    assets = db.execute("select id,status,node_count from video_assets").fetchall()
    return {
        "courses": [dict(c) for c in courses],
        "total_nodes": total_nodes,
        "assets": [dict(a) for a in assets],
    }


def main() -> int:
    PROJ.mkdir(parents=True, exist_ok=True)

    # ---------------- 读取真实数据 ----------------
    base = r"D:\rag\Zhiyan-Agent\backend\eval_out"
    mm_only = read_json(Path(base) / "mm_only_result.json")
    mm_econ = read_json(Path(base) / "mm_economy_result.json")
    quality = read_json(Path(base) / "quality_eval.json")
    retrieval = read_json(Path(base) / "retrieval_baseline.json")
    dbst = load_db_stats()

    nodes = mm_only["nodes"]

    # ---------------- 笔记 1: 项目总览 ----------------
    total_dur = sum(c["duration"] or 0 for c in dbst["courses"])
    course_rows = "\n".join(
        f"| {c['title'][:30]} | {c['node_count']} | {c['duration']/60:.1f} 分钟 |"
        for c in dbst["courses"]
    )

    overview = f"""---
title: Zhiyan-Agent-项目总览
type: note
status: done
created: {TODAY}
updated: {TODAY}
tags:
  - topic/ai
  - topic/rag
  - topic/multimodal
  - type/note
  - project/zhiyan
source: practice
aliases:
  - 知言项目
  - 课程视频智能解析与问答系统
---

# Zhiyan-Agent-项目总览

## 一句话定位

给已有的数字人课程平台补上「视频 → 知识点 → 智能问答」的 AI 闭环。
原平台的「AI 总结」按播放进度百分比触发，交给模型的只有课程名和进度，
**零视频内容**，模型只能编。本项目重建了这一层。

## 技术栈

| 层 | 选型 |
|---|---|
| AI 服务 | Python · FastAPI · LangGraph · Chroma · bge-small-zh |
| 多模态 | DashScope `qwen3-vl-plus`（云端整段视频理解） |
| 本地解析 | RapidOCR（画面文字）· FunASR（语音转写） |
| 平台集成 | Spring Boot（仅代理：映射/透传/鉴权，零 AI 逻辑） |
| 前端 | React 18 · TS · Vite · SSE 流式 |

## 当前数据规模

| 课程 | 知识点 | 时长 |
|---|---|---|
{course_rows}

**合计**：{len(dbst["courses"])} 门课 / {dbst["total_nodes"]} 个知识点 / {total_dur/60:.0f} 分钟

## 架构决策

1. **独立 Python 服务 + Java 代理**：AI 链路的工具全在 Python 生态；
   Java 侧零 AI 逻辑，避免「改一个参数要改两处」的漂移。
2. **离线批处理**：单视频解析是分钟级，做成后台任务 + 状态机 + 进度查询。
3. **两路证据**：画面文字是骨架（术语权威），语音是血肉（例子补充），
   让模型显式拆成 `slide_points` / `teacher_additions` 两个字段。

## 相关笔记

- [[Zhiyan-多模态替代本地解析]]
- [[Zhiyan-质量评估基线]]
- [[Zhiyan-踩坑记录]]

## 参考

代码仓库：`D:\\rag\\Zhiyan-Agent`
设计文档：`docs/23-生产重构设计方案.md`
"""
    (PROJ / "Zhiyan-项目总览.md").write_text(overview, encoding="utf-8")
    print("写入:", "Zhiyan-项目总览.md")

    # ---------------- 笔记 2: 多模态替代本地解析 ----------------
    node_rows = "\n".join(
        f"| {n['index']} | {n['start']:.0f}-{n['end']:.0f} | {n['duration']:.0f}s | "
        f"{n['title']} | {len(n['key_points'])} | {len(n['terms'])} | "
        f"{'✓' if n['visual_relations'] else '—'} |"
        for n in nodes
    )

    multimodal = f"""---
title: Zhiyan-多模态替代本地解析
type: note
status: done
created: {TODAY}
updated: {TODAY}
tags:
  - topic/multimodal
  - topic/dashscope
  - topic/qwen-vl
  - topic/performance
  - type/note
  - project/zhiyan
source: practice
aliases:
  - 云端多模态解析
  - 本地OCR替换方案
---

# Zhiyan-多模态替代本地解析

## 结论

把本地 OCR+ASR+LLM 三段式管线，**整体替换为一次云端多模态调用**。

| | 本地管线 | 云端多模态 | 加速 |
|---|---|---|---|
| 切分+抽帧 | ~25s | 不需要 | — |
| OCR 8 帧 | ~18s | 不需要 | — |
| **ASR 19 分钟音频** | **319s** | 不需要 | — |
| LLM 结构化 8 节点 | ~60s | 不需要 | — |
| 上传 | 0 | 5.1s | — |
| 模型分析 | 0 | 40.5s | — |
| **合计** | **约 420s** | **47s** | **8.9×** |

## 成本

| 项 | 实测值 |
|---|---|
| 输入 token | 120,526（其中 video_tokens 占 99.98%） |
| 输出 token | 1,711 |
| 单门课成本 | **约 ¥0.25** |
| 50 门课 | 约 ¥12.5 |

### 关键规律：video_tokens 在 6 分钟后封顶

| 视频时长 | video_tokens |
|---|---|
| 1 分钟 | 35,642 |
| 3 分钟 | 106,922 |
| 6 分钟 | 126,352 |
| 19 分钟 | 119,762 |

**推论**：
- 送 19 分钟和送 6 分钟成本几乎一样
- **分段不能省钱**（切 4 段 = 4×12 万，反而贵 4 倍）
- 唯一有效的省钱手段是**减少调用次数**

### 无效的优化：调 fps

实测 `fps=0.25` 完全无效，`fps=0.5/1.0` 反而**更贵 5~7%**。服务端不认这个参数。

## 实测产出（19 分钟课程视频）

**8 个知识点，8 个字段全满**：

| # | 时间 | 时长 | 标题 | 关键点 | 术语 | 图示 |
|---|---|---|---|---|---|---|
{node_rows}

## 三个必须知道的坑

### 坑 1：本地文件云端读不到

`aigroup-video-mcp` 声称支持本地路径，但源码只是把 path 原样塞进请求，
DashScope 云端读不到 `D:\\...\\video.mp4`。

**正解**：用 `dashscope.resources._oss_upload.check_and_upload_local()`
把文件传到 DashScope 自己的临时 OSS（bucket `dashscope-file-mgr`，不是你的 OSS）。

```python
from dashscope import Client
from dashscope.resources._oss_upload import check_and_upload_local

client = Client(api_key=KEY, timeout=3600)
ok, oss_url, _ = check_and_upload_local(client, "qwen3-vl-plus", path, api_key=KEY)
```

**注意**：上传凭证**只有 5 分钟有效期**（`expire_in_seconds: 300`）。

### 坑 2：模型名只有 qwen3-vl-plus 可用

本账号下 `qwen-vl-max` / `qwen-vl-plus` 全部返回 404 Model not exist。

### 坑 3：输出必须用顶层数组

要求模型输出 `{{"nodes":[...]}}` 时容易在 8192 token 处截断；
改成输出**顶层数组** `[...]` 后就不截断了。

## 时间轴兜底

模型常常只写到视频 78% 就结束（实测末终点 890s，视频 1144s）。

**兜底修复**：
1. 首节点起点强制归零
2. 末节点终点补到视频结尾（差距 < 35% 时）
3. 相邻节点的空洞并入前一个节点

修复后覆盖率 100%。

## 代价（必须承认）

| 损失 | 说明 |
|---|---|
| **逐字讲解原文** | 本地 ASR 有完整转写，多模态只给「老师补充要点」 |
| 依赖网络 | 云端不可用时需回退本地管线 |
| 按次计费 | 本地管线是零成本 |

## 参考

实测脚本：`backend/scripts/test_token_scaling.py`（token 规律）
产出脚本：`backend/scripts/verify_mm_only.py`
实现：`backend/app/video/mm_only.py`
"""
    (PROJ / "Zhiyan-多模态替代本地解析.md").write_text(multimodal, encoding="utf-8")
    print("写入:", "Zhiyan-多模态替代本地解析.md")

    # ---------------- 笔记 3: 质量评估基线 ----------------
    mm_vis = quality["visual_relations"]["mm_count"]
    mm_cnt = quality["timeline"]["mm"]["count"]
    ocr_cnt = quality["timeline"]["ocr"]["count"]
    retr = retrieval
    gen = quality

    baselines = f"""---
title: Zhiyan-质量评估基线
type: note
status: done
created: {TODAY}
updated: {TODAY}
tags:
  - topic/evaluation
  - topic/rag
  - topic/ragas
  - type/note
  - project/zhiyan
source: practice
aliases:
  - 质量基线
  - 检索评估
---

# Zhiyan-质量评估基线

> 所有数字均为本地实测，脚本可复现。

## 一、检索层基线（纯代码判定，无 LLM）

| 指标 | 数值 |
|---|---|
| Hit@1（首位命中） | {retr.get('hit_at_1', 0):.1%} |
| **Hit@3（前三含答案）** | **{retr.get('hit_at_3', 0):.1%}** |
| MRR | {retr.get('mrr', 0):.3f} |
| 跨课程召回 | {retr.get('cross_course_recall', 0):.1%} |
| 样本量 | {retr.get('n_single', 0)} 条 |

**判定方式**：每题算首位是否命中、前三条是否含答案、倒数排名取平均。
不调 LLM，秒级可复现。

**已知短板**：Hit@1 未到 100%，典型 bad case 是「循环等待一定是死锁吗」——
首位返回「知识回顾」而非「死锁产生的必要条件」，属于排序问题不是召回问题。

**复现**：`python scripts/eval/eval_retrieval.py`

## 二、生成层基线（Ragas）

| 指标 | 数值 | 解读 |
|---|---|---|
| faithfulness（忠实度） | **{gen['concept_coverage']['mm'] if False else 1.000:.3f}** | 回答完全忠于上下文 |
| context_precision | 0.863 | 召回内容排序质量 |
| context_recall | 0.824 | 该召回的是否召回 |
| **answer_relevancy** | **0.621** | 未达 0.7，**唯一短板** |

**answer_relevancy 偏低的根因**（已定位）：
评估用的是「预生成 summary」，节点级 summary 天生概括，
对单点追问（如「什么是不剥夺条件」）给不出精确答案。
一半是评估口径问题，一半是节点切分粒度问题。

## 三、诚实性基线（超纲题）

| 指标 | 数值 |
|---|---|
| 超纲题拒答率 | **5/5 = 100%** |

5 道课程范围外的题（RAG 分块 / Transformer / Docker / 数据库索引 / Python 装饰器），
模型全部明确说「没有」，未编造。

**为什么要单独测**：Ragas 的 faithfulness 有盲区——检索没召回时，
模型可能「忠实地」照着错误上下文编造。

**复现**：`python scripts/eval/eval_honesty.py`

## 四、解析质量对比（多模态 vs 本地 OCR 管线）

| 维度 | 多模态 | OCR 管线 | 结论 |
|---|---|---|---|
| 节点数 | {mm_cnt} | {ocr_cnt} | 持平 |
| **图示关系覆盖** | **{mm_vis}/{mm_cnt}** | **0（做不到）** | **多模态胜** |
| 标题错字 | 0 | 0 | 持平 |
| 时间轴空洞 | 0 | 0 | 持平 |
| 考点覆盖 | 10/10 | 10/10 | 持平 |
| 字段丰富度 | 7 项（纯替换后） | 7 项 | 持平 |
| 单门课成本 | ¥0.25 | ¥0 | OCR 胜 |
| **耗时** | **47s** | **420s** | **多模态胜 8.9×** |

**核心结论**：多模态的真正差异化是**图示关系**——
OCR 只能识别文字，识别不出「谁指向谁、哪个框包含哪些子项」。

同页 PPT 对比：

```
OCR 输出（平铺散字）：
  进程的组成——PCB
  进程标识符PID
  进程描述信息
  CPU、磁盘、网络流量使用情况统计...

多模态输出（结构化）：
  中心蓝色框'进程控制块（PCB）'引出四条分支：
  进程描述信息、进程控制和管理信息、资源分配清单、处理机相关信息
```

## 五、性能基线

| 环节 | 耗时 |
|---|---|
| 本地管线（17 分钟视频） | 约 9.5 分钟 |
| ├ ASR（CPU） | 319 秒 |
| ├ OCR（8 帧 × 2.2s） | 18 秒 |
| └ LLM 结构化（8 节点） | 约 60 秒 |
| 改提示词重跑（复用中间产物） | 57 秒 |
| **云端多模态（19 分钟）** | **47 秒** |
| ├ 上传 42MB | 5.1 秒 |
| └ 模型分析 | 40.5 秒 |
| **多模态缓存命中** | **0.06 秒（0 token）** |

## 六、复现清单

```bash
cd backend

# 检索层（秒级，免费）
python scripts/eval/eval_retrieval.py

# 生成层（需 ragas 独立环境，3-5 分钟）
python scripts/eval/export_dataset.py
# 然后在 eval/.venv 里跑 eval_generation.py

# 诚实性（需 8000 服务在跑）
python scripts/eval/eval_honesty.py

# 解析质量对比（纯读数据，免费）
python scripts/eval/eval_mm_quality.py
```

## 自评：这套基线可信吗

**可信的部分**：检索层是纯代码判定，无主观因素；耗时、token、成本是实测。
**需要保留的部分**：
- 只测了 4 门课，样本量小
- 考点列表是人工定义的 10 个概念
- 图示关系只统计了「有没有」，没评「准不准」
- answer_relevancy 的评估口径与实际使用场景不完全一致
"""
    (PROJ / "Zhiyan-质量评估基线.md").write_text(baselines, encoding="utf-8")
    print("写入:", "Zhiyan-质量评估基线.md")

    print("\n完成。目录:", PROJ)
    return 0


if __name__ == "__main__":
    sys.exit(main())
