# 知言 Agent（Zhiyan-Agent）

> 面向在线课程学习平台的 AI 学习助手：**基于讲义作答（RAG）+ 会调工具（Agent）+ 记得住上下文（Memory）**。

面向课程《All-in-RAG · RAG 技术全栈》，学生在单页 Web 对话界面中直接用自然语言提问，答案严格依据讲义内容生成，并附带可溯源引用角标；同时支持章节提纲、交互式出题判分、学习画像记录与跨会话记忆。

形态为**单页对话应用**，三栏布局：左侧会话列表与记忆卡片，中间对话区，右侧引用/原文片段面板。验收目标是**一条启动命令 → 打开浏览器 → 直接对话演示**。

---

## 1. 核心能力

| 能力 | 说明 |
|---|---|
| **混合检索 RAG** | 向量检索（Chroma + bge-small-zh）+ BM25（jieba 分词）双路召回，RRF 加权融合后取 Top-5；向量侧异常自动降级为纯 BM25 |
| **引用溯源** | 工具输出内嵌 `<<CIT>>` 结构化标记，后端剥离后转为 `citations` 事件，前端右栏展示章节/小节/原文片段/相关度 |
| **Agent 编排** | LangGraph `StateGraph`，`agent ⇄ tools` 条件边循环，最多 4 轮工具调用；工具报错回传给模型自愈重试 |
| **5 个内置工具** | `search_course`（讲义检索）、`get_chapter_outline`（章节提纲）、`generate_quiz`（出题）、`save_learning_note`（记笔记）、`get_learning_profile`（读画像） |
| **交互式出题判分** | 生成单选 + 简答混合题卡；客观题本地判分，简答题由 LLM 判分并给出逐题反馈；错题自动写入学习画像的「薄弱点」与「最近练习」 |
| **三层记忆** | L1 短期：LangGraph `AsyncSqliteSaver` 按 `thread_id` 持久化对话状态；L2 摘要：消息数超阈值后由 LLM 压缩为摘要；L3 画像：全局键值（学习目标 / 已学章节 / 薄弱点），每轮注入系统提示 |
| **全链路流式** | SSE 推送 10 类事件（`meta/memory/thinking/tool_call/tool_result/citations/quiz/token/done/error`），支持推理内容展示、断连中止 |
| **健康检查** | `GET /api/health` 汇总 LLM 网关可达性、索引块数、检索模式；索引构建失败不阻断服务启动 |

> 明确不做：登录鉴权、多租户、课程后台、图谱 RAG、多 Agent 协作、移动端适配。

---

## 2. 技术栈

**后端**：Python + FastAPI + Uvicorn + Pydantic v2

- 编排：`langgraph` 1.2.x、`langchain` 1.4.x、`langchain-openai` 1.7.x（`ChatOpenAI` 指向任意 OpenAI 兼容网关）
- 记忆持久化：`langgraph-checkpoint-sqlite`（`AsyncSqliteSaver`）+ SQLite 业务表
- RAG：`langchain-chroma`、`chromadb` 1.5.x、`langchain-text-splitters`、`rank-bm25` + `jieba`
- 嵌入：`fastembed` 0.9.x（ONNX 推理）加载 `BAAI/bge-small-zh-v1.5`（512 维），支持本地离线模型目录

**前端**：React 18.3 + TypeScript 5.6 + Vite 5 + Tailwind CSS 3.4 + `react-markdown` + `remark-gfm`（无路由库，`App.tsx` 手工编排状态）

**存储**：

- 向量库：**Chroma** 本地持久化（`backend/app/rag/store.py` 为唯一工厂入口，便于替换为 Milvus/Qdrant）
- 关系/会话库：**SQLite**（`sessions` / `messages` / `summaries` / `profile` / `quizzes` 五表）
- 检查点：`backend/app/data/checkpoints.sqlite`

**LLM**：任意 OpenAI 兼容网关，默认 `LLM_BASE_URL=http://127.0.0.1:8326/v1`；`LLM_MODEL` 留空时自动从 `/v1/models` 取首个可用模型。

---

## 3. 整体架构

```
浏览器 (React 单页)
   │  REST: /api/sessions, /api/health, /api/profile, /api/quiz
   │  SSE : POST /api/chat/stream
   ▼
FastAPI (backend/app)
   ├─ api/          会话 / 对话流 / 系统 / 判分 四个 router
   ├─ agent/        LangGraph 图（agent ⇄ tools）、5 个工具、提示词、LLM 单例
   ├─ rag/          切块入库、混合检索 + RRF、Chroma 工厂、fastembed 包装
   └─ memory/       SQLite CRUD（会话/消息/摘要/画像/题目）
         │
         ├─ Chroma 向量库 + bge-small-zh 嵌入
         ├─ BM25 索引（来自缓存 chunks.json）
         ├─ zhiyan.db（业务数据）
         └─ checkpoints.sqlite（对话状态）
```

对话主链路：

1. `POST /api/chat/stream` 接收消息 → 创建/复用 `thread_id`（= session_id）
2. LangGraph 执行 `agent_node`：注入系统提示 + 记忆块 + 历史 → 模型决定直接回答或调用工具
3. `tools_node` 执行工具（检索/提纲/出题/笔记/画像），结果回传模型进入下一轮（≤4 轮）
4. `graph.astream_events` 被翻译为 SSE 事件；消息、引用、题目落库
5. 消息数超阈值触发后台摘要；`done` 事件结束本轮

---

## 4. 目录结构

```
Zhiyan-Agent/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 入口：lifespan 建索引、挂载 router、CORS
│   │   ├── config.py            # 全部常量与环境变量、resolve_model()
│   │   ├── agent/
│   │   │   ├── graph.py         # LangGraph 图、工具循环、摘要、引用合并
│   │   │   ├── tools.py         # 5 个 @tool + <<CIT>> / <<QUIZ>> 标记处理
│   │   │   ├── prompts.py       # 系统提示词、记忆块模板、摘要提示词
│   │   │   └── llm.py           # ChatOpenAI 单例缓存
│   │   ├── rag/
│   │   │   ├── ingest.py        # Markdown 切节 → 切块 → 幂等入库（SHA256 manifest）
│   │   │   ├── retriever.py     # BM25 + 向量 → RRF 融合 → 引用
│   │   │   ├── store.py         # Chroma 工厂
│   │   │   └── embeddings.py    # fastembed → LangChain Embeddings
│   │   ├── memory/store.py      # SQLite 全量 CRUD
│   │   ├── api/                 # chat / sessions / system / quiz
│   │   └── data/
│   │       ├── courses/all-in-rag/*.md   # 课程语料（4 章）
│   │       ├── index/           # chunks.json + manifest.json
│   │       ├── chroma/          # 向量库持久化
│   │       ├── models/          # 本地 bge 模型目录（可选）
│   │       ├── zhiyan.db        # 业务库
│   │       └── checkpoints.sqlite
│   ├── scripts/                 # bootstrap / smoke_test / probe_stream / test_quiz
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── App.tsx              # 三栏布局 + 全部状态编排 + SSE 消费
│   │   ├── api.ts               # REST 封装 + streamChat(SSE 解析)
│   │   ├── types.ts             # 共享类型 + SseEvent 联合类型（前后端契约）
│   │   └── components/          # SessionSidebar / ChatPanel / MessageList /
│   │                            # AssistantMessage / ToolCallCard / Composer /
│   │                            # CitationPanel / QuizCard / ContextBar
│   ├── vite.config.ts           # /api 代理到 127.0.0.1:8000
│   └── package.json
├── scripts/
│   ├── install.ps1              # 一次性安装（venv + pip + npm）
│   ├── start.ps1                # 一键启动前后端 + 健康检查 + 开浏览器
│   └── check_stream.py          # Playwright 验证流式渲染
├── docs/
│   ├── 01-设计方案.md            # 完整设计文档（架构/API/SSE 协议/验收清单）
│   └── screenshots/
└── plan.md
```

---

## 5. 快速开始

### 环境要求

- Windows + PowerShell（脚本为 `.ps1`）
- Python 3.11+、Node.js 18+
- 一个可用的 OpenAI 兼容 LLM 网关（本地或远程）

### 1) 配置环境变量

```powershell
Copy-Item backend\.env.example backend\.env
```

编辑 `backend/.env`：

```ini
LLM_BASE_URL=http://127.0.0.1:8326/v1   # OpenAI 兼容网关地址
LLM_API_KEY=                            # 无鉴权可留空
LLM_MODEL=                              # 留空则自动获取首个可用模型
EMBEDDING_MODEL=BAAI/bge-small-zh-v1.5
COURSE_ID=all-in-rag
```

### 2) 安装依赖

```powershell
cd D:\rag\Zhiyan-Agent
.\scripts\install.ps1
```

脚本会创建 `backend\.venv`、安装 Python 与前端依赖（jieba 单独 `--no-build-isolation` 安装）。

### 3) 初始化索引

```powershell
backend\.venv\Scripts\python.exe backend\scripts\bootstrap.py
```

首次会下载 bge 模型（约 90MB），然后切块入库并执行 3 条检索自检。

### 4) 启动

```powershell
.\scripts\start.ps1
```

脚本会检查端口占用、后台启动后端与前端、轮询 `/api/health` 直至就绪，并自动打开浏览器。

- 前端：http://127.0.0.1:5173
- 后端：http://127.0.0.1:8000
- API 文档：http://127.0.0.1:8000/docs

### 手动启动

```powershell
# 后端
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 前端
cd frontend
npm install
npm run dev
```

---

## 6. API 一览

| 方法 | 路径 | 说明 |
|---|---|---|
| `POST` | `/api/chat/stream` | 对话主接口，返回 `text/event-stream` |
| `GET` | `/api/sessions` | 会话列表 |
| `POST` | `/api/sessions` | 新建会话（自动生成标题） |
| `DELETE` | `/api/sessions/{id}` | 删除会话及其消息/检查点 |
| `GET` | `/api/sessions/{id}/messages` | 历史消息（含引用与工具调用） |
| `GET` | `/api/health` | LLM 可达性 + 索引块数 + 检索模式 |
| `GET` | `/api/profile` | 读取学习画像 |
| `DELETE` | `/api/profile` | 清空学习画像 |
| `POST` | `/api/quiz/submit` | 提交作答（客观题本地判、简答题 LLM 判） |
| `GET` | `/api/quiz/stats` | 按章节统计正确率 |

### SSE 事件协议（前后端唯一契约）

`meta` → `memory` →（`thinking` | `tool_call` / `tool_result`）× N → `citations` / `quiz` → `token`* → `done`，异常时 `error`。

---

## 7. 检索参数与数据

| 参数 | 默认值 |
|---|---|
| `CHUNK_SIZE` / `OVERLAP` | 400 / 80 |
| `TOP_K_VECTOR` / `TOP_K_BM25` | 20 / 20 |
| `TOP_K_FINAL` | 5 |
| `RRF_K` | 60 |
| 融合权重 | 向量 0.6 / BM25 0.4 |
| `MAX_TOOL_ROUNDS` | 4 |
| `MAX_HISTORY_MESSAGES` | 12 |
| `SUMMARY_TRIGGER` | 14 |

切块策略：Markdown 先按 `#` / `##` 切节，再用中文分隔符递归切分；`chunk_id` 取内容 SHA1 前 16 位；入库幂等——按文件 SHA256 比对 `manifest.json`，未变更则复用缓存块。

语料位于 `backend/app/data/courses/all-in-rag/`，共 4 章（RAG 入门 / 数据与索引 / 检索 / 生成与评估）。替换课程只需替换该目录并调整 `COURSE_ID`。

---

## 8. 验证脚本

| 脚本 | 用途 |
|---|---|
| `backend/scripts/bootstrap.py` | 建索引、下载模型、检索自检、环境检查 |
| `backend/scripts/smoke_test.py` | 端到端 SSE 冒烟测试（统计事件与 token） |
| `backend/scripts/probe_stream.py` | 检测 token 是否逐块到达，对比直连与 Vite 代理 |
| `backend/scripts/test_quiz.py` | 出题 → 作答 → 判分 全链路验证 |
| `scripts/check_stream.py` | Playwright 无头浏览器验证前端流式渲染（内含本机 Chrome 路径，换机需改） |

---

## 9. 已知限制

- 单用户、单课程，**无鉴权**；学习画像为全局唯一一份
- CORS 白名单写死为 `5173` 端口，换端口需改 `backend/app/main.py`
- 仅支持 Windows（依赖 `.ps1` 脚本与本地路径约定）
- BM25 索引在进程内构建，语料大幅扩张后需考虑外置

---

## 10. 相关文档

- [docs/01-设计方案.md](docs/01-设计方案.md) — 背景目标、关键决策、总体架构、数据模型、RAG 管线、Agent 图、记忆分层、API 表、SSE 协议、演示脚本、验收清单、风险与里程碑
- [frontend/README.md](frontend/README.md) — 前端目录说明与 SSE 契约
- [plan.md](plan.md) — 项目初始目标
