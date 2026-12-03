# Zhiyan-Agent（知言）

把录播课程视频变成**可检索、可问答、可回溯**的知识点。

给已有的数字人课程平台补上 AI 闭环：

```
视频 MP4
  │ ① 云端多模态解析（qwen3-vl-plus 一次调用）
  │    切分知识点 + 读画面文字 + 拆图示关系 + 听老师讲解
  ▼
知识点（带 start/end 时间戳）+ 向量索引
  │
  ├─► 课程旁听智能体：结合当前播放位置回答「这里讲的什么」
  └─► 跨课程总智能体：回答「哪门课讲过 PV 操作」
        │
        ▼
Spring Boot 代理（JWT → X-User-Id）→ React 前端
```

---

## 一、核心数据（全部实测）

| 维度 | 数值 |
|---|---|
| 解析方式 | 云端多模态，**47 秒**（本地 OCR+ASR 需 420 秒，8.9 倍） |
| 单课成本 | 约 **¥0.25** |
| 知识点产出 | 8/8 节点含**图示关系**（本地 OCR 为 0） |
| 检索 | Hit@3 **100%**、MRR 0.900 |
| 生成 | faithfulness **1.000**、answer_relevancy 0.621（短板） |
| 诚实性 | 超纲题拒答 **5/5** |

---

## 二、目录结构

```
Zhiyan-Agent/
├── AGENTS.md       ← 约束文档（改动前必读）
├── docs/           ← 设计、实测、复盘（29 篇）
├── backend-java/   ← Spring Boot 3（零 AI 逻辑，只做代理）
├── backend-ai/     ← Python AI 服务（FastAPI + LangGraph + 多模态）
├── frontend/       ← 宿主平台前台（React 18 + TS + Vite）
└── admin/          ← 后台管理（React 18 + TS + Vite）
```

---

## 三、快速启动

### 1. Python AI 服务（8000）

```bash
cd backend-ai/backend

# 首次：建虚拟环境
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt   # Windows
# source .venv/bin/activate && pip install -r requirements.txt   # Linux/Mac

# 配置（必填 DASHSCOPE_API_KEY，否则云端解析不可用）
cp .env.example .env
# 编辑 .env

# 启动
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

验证：`curl http://127.0.0.1:8000/api/health`

### 2. Spring Boot（8081）

```bash
cd backend-java/backend
mvn spring-boot:run
```

### 3. 前台（5173）

```bash
cd frontend
npm install
npm run dev
```

访问 http://127.0.0.1:5173

### 4. 后台管理（5174）

```bash
cd admin
npm install
npm run dev
```

访问 http://127.0.0.1:5174

> **代理顺序很关键**：`vite.config.ts` 里 `/api/assets` → `:8000`
> 必须排在 `/api` → `:8081` 之前，否则资产接口 404。

---

## 四、首次使用流程

```
① 登录后台 → 建立大课程（分类）
② 新建课程 → 上传视频（当前需用已有数据或调 Python 接口）
③ 点「开始解析」→ 云端多模态解析约 47 秒
④ 解析完成 → 知识库可用，前台可问答
```

> 后台上传接口尚未实现（见 AGENTS.md「已知缺口」）。

---

## 五、验证与评估

```bash
cd backend-ai/backend

# 检索层（纯代码判定，秒级，免费）
python scripts/eval/eval_retrieval.py

# 诚实性（需 8000 服务在跑）
python scripts/eval/eval_honesty.py

# 多模态解析质量对比（纯读数据，免费）
python scripts/eval/eval_mm_quality.py

# 缓存与重试自检（零成本）
python scripts/test_retry_mock.py
```

详细基线见 `docs/27-多模态质量评估.md`。

---

## 六、关键设计决策

| 决策 | 理由 |
|---|---|
| **Java 侧零 AI 逻辑** | 避免「改一个参数要改两处」的双实现漂移 |
| **云端多模态替代本地 OCR/ASR** | 本地 ASR 在 CPU 上 319 秒是瓶颈；云端 47 秒且能看图 |
| **失败即停不回退本地** | 回退会把「失败」变成「慢 10 倍的成功」，掩盖真实问题 |
| **知识库 key = 平台课程 UUID** | 单一事实源，不用维护 slug ↔ UUID 映射 |
| **解析三层防重复** | 数据唯一约束 + 行锁 + 乐观锁，解决覆盖写问题 |

完整约束见 [AGENTS.md](./AGENTS.md)。

---

## 七、文档索引

| 文档 | 内容 |
|---|---|
| `docs/23-生产重构设计方案.md` | MCP + 同步解析 + 后台管理架构 |
| `docs/25-多模态实测报告.md` | 真实调用数据（延迟/成本/坑） |
| `docs/26-多模态成本优化.md` | ¥3.2 → ¥0.25 的优化过程 |
| `docs/27-多模态质量评估.md` | 多模态 vs OCR 对比（7/8 vs 0 图示关系） |
| `docs/29-课程层级与后台管理设计.md` | 三层结构 + 防重复机制 |
| `docs/16-面试问答.md` | 52 题项目讲解问答 |

---

## 八、技术栈

| 层 | 选型 |
|---|---|
| AI 服务 | Python 3.12 · FastAPI · LangGraph · Chroma · bge-small-zh |
| 多模态 | DashScope `qwen3-vl-plus`（整段视频理解） |
| 检索 | BM25（jieba）+ 向量 + RRF 融合（0.4 / 0.6, k=60） |
| 宿主 | Spring Boot 3.1.5 · Java 17 · MySQL 8 |
| 前端 | React 18 · TypeScript · Vite 5 · Tailwind 3 |
| 评估 | Ragas（独立 venv）+ 纯代码检索评测 |

---

## 九、许可与说明

本项目为企业实习期间的工程实践，代码与数据仅用于学习与答辩演示。
课程视频版权归原作者所有，仓库不包含视频文件。
