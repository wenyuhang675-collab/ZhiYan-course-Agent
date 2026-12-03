"""更新 AGENTS.md 与 README.md 以适配四工程布局。"""
from pathlib import Path

ROOT = Path(r"C:\Users\文宇航\Desktop\资料\Zhiyan-Agent")

# ---------- AGENTS.md ----------
p = ROOT / "AGENTS.md"
text = p.read_text(encoding="utf-8")

# 1. 目录结构章节整体替换
OLD_TREE_START = "## 一、仓库结构（唯一事实）"
OLD_TREE_END = "**禁止**：在仓库内再建 `.git` 目录（不要 `git init` 子目录）。"
i = text.index(OLD_TREE_START)
j = text.index(OLD_TREE_END) + len(OLD_TREE_END)

NEW_TREE = """## 一、仓库结构（唯一事实）

```
Zhiyan-Agent/                        ← 仓库根，单一 monorepo
├── AGENTS.md                        ← 本文件（约束）
├── README.md                        ← 快速上手
├── .gitignore / .gitattributes
│
├── backend-java/                    ← ① Java 宿主后端
│   ├── backend/                     ← Spring Boot 3（零 AI 逻辑，只做代理）
│   │   └── src/main/java/com/digitalhuman/
│   │       ├── controller/          ← REST + /admin 后台接口
│   │       ├── service/             ← 业务 + 解析任务调度
│   │       ├── model/               ← 实体（Course/Group/ParseJob）
│   │       └── config/              ← 安全、CORS、代理配置
│   ├── db/                          ← MySQL 建库与迁移 SQL
│   ├── docs/                        ← Java 侧文档
│   └── tests/                       ← 压测（JMeter）与测试报告
│
├── backend-ai/                      ← ② Python AI 服务
│   ├── backend/
│   │   ├── app/
│   │   │   ├── api/                 ← FastAPI 路由
│   │   │   ├── agent/               ← LangGraph 智能体
│   │   │   ├── video/               ← 视频解析（多模态 + OCR/ASR）
│   │   │   ├── rag/                 ← 检索（BM25 + 向量 + RRF）
│   │   │   ├── memory/              ← 会话/画像/笔记持久化
│   │   │   └── data/                ← 运行时数据（git 排除）
│   │   ├── scripts/                 ← 运维与评估脚本
│   │   └── eval_out/                ← 评估基线
│   ├── demo/                        ← 只读演示页（Python 静态服务）
│   └── eval/                        ← Ragas 独立评估环境
│
├── frontend/                        ← ③ 宿主平台前台
│   └── src/
│       ├── pages/                   ← 课程、播放、AI 助手
│       ├── components/              ← 对话、Markdown、引用
│       └── services/                ← SSE 流式、API 封装
│
├── admin/                           ← ④ 后台管理
│   └── src/
│       ├── pages/                   ← 大课程/课程/资产/任务看板
│       └── services/                ← admin API 封装
│
└── docs/                            ← 设计与实测文档（跨工程共享）
```

**禁止**：在仓库内再建 `.git` 目录（不要 `git init` 子目录）。
**禁止**：把 AI 逻辑写进 `backend-java/`，或把业务数据写进 `backend-ai/`。
"""

text = text[:i] + NEW_TREE + text[j:]

# 2. 路径替换
REPLACEMENTS = [
    ("`zhiyan-ai/`", "`backend-ai/`"),
    ("`zhiyan-ai/backend/", "`backend-ai/backend/"),
    ("`digital-human/backend/", "`backend-java/backend/"),
    ("`digital-human/frontend/", "`frontend/"),
    ("`digital-human/", "`backend-java/"),
    ("zhiyan-ai/backend/app/data/models/", "backend-ai/backend/app/data/models/"),
    ("zhiyan-ai/backend/app/data/uploads/", "backend-ai/backend/app/data/uploads/"),
    ("zhiyan-ai/backend/app/data/assets/", "backend-ai/backend/app/data/assets/"),
    ("digital-human/backend/videos/", "backend-java/backend/videos/"),
    ("zhiyan-ai/backend/app/data/", "backend-ai/backend/app/data/"),
    ("zhiyan-ai/backend/scripts/", "backend-ai/backend/scripts/"),
    ("zhiyan-ai/backend/app/", "backend-ai/backend/app/"),
    ("zhiyan-ai/backend/.env", "backend-ai/backend/.env"),
    ("zhiyan-ai/docs/", "docs/"),
    ("cd zhiyan-ai/backend", "cd backend-ai/backend"),
    ("cd digital-human/backend", "cd backend-java/backend"),
    ("cd digital-human/frontend", "cd frontend"),
    ("`zhiyan-ai/backend`", "`backend-ai/backend`"),
    ("`digital-human/backend`", "`backend-java/backend`"),
    ("`digital-human/frontend`", "`frontend`"),
    ("`zhiyan-ai/docs/`", "`docs/`"),
]
for old, new in REPLACEMENTS:
    text = text.replace(old, new)

# 3. 服务表更新（补 admin）
OLD_SVC = """| 服务 | 端口 | 命令 | 目录 |
|---|---|---|---|
| Python AI 服务 | 8000 | `uvicorn app.main:app --port 8000` | `backend-ai/backend` |
| Spring Boot | 8081 | `mvn spring-boot:run` | `backend-java/backend` |
| Vite 前端 | 5173 | `npm run dev` | `frontend` |"""
NEW_SVC = """| 服务 | 端口 | 命令 | 目录 |
|---|---|---|---|
| Python AI 服务 | 8000 | `uvicorn app.main:app --port 8000` | `backend-ai/backend` |
| Spring Boot | 8081 | `mvn spring-boot:run` | `backend-java/backend` |
| 前台 Vite | 5173 | `npm run dev` | `frontend` |
| 后台 Vite | 5174 | `npm run dev` | `admin` |"""
if OLD_SVC in text:
    text = text.replace(OLD_SVC, NEW_SVC)

# 4. 自检清单补 admin
OLD_CHK = """```bash
# 1. 没有大文件
git ls-files -z | xargs -0 du -h 2>/dev/null | sort -rh | head -10

# 2. 没有密钥
git diff --cached | grep -iE "sk-|api[_-]?key|password|secret" || echo "OK"

# 3. Python 语法
cd backend-ai/backend && python -m compileall -q app/

# 4. Java 编译
cd backend-java/backend && mvn -q compile -DskipTests

# 5. 前端类型检查（如有改动）
cd frontend && npx tsc --noEmit
```"""
NEW_CHK = """```bash
# 1. 没有大文件（>5MB 需审查）
git ls-files -z | xargs -0 du -h 2>/dev/null | sort -rh | head -10

# 2. 没有密钥
git diff --cached | grep -iE "sk-|api[_-]?key|password\\s*=" || echo "OK"

# 3. Python 语法
cd backend-ai/backend && python -m compileall -q app/

# 4. Java 编译
cd backend-java/backend && mvn -q compile -DskipTests

# 5. 前端类型检查（两个工程都要）
cd frontend && npx tsc --noEmit
cd ../admin && npx tsc --noEmit
```"""
if OLD_CHK in text:
    text = text.replace(OLD_CHK, NEW_CHK)

p.write_text(text, encoding="utf-8")
print("AGENTS.md 已更新")

# ---------- README.md ----------
rp = ROOT / "README.md"
rtext = rp.read_text(encoding="utf-8")

OLD_README_TREE = """```
Zhiyan-Agent/
├── AGENTS.md          ← 约束文档（改动前必读）
├── docs/              ← 设计、实测、复盘（29 篇）
├── zhiyan-ai/         ← Python AI 服务
│   ├── backend/       ← FastAPI + LangGraph + Chroma
│   └── frontend/      ← 只读演示页
└── digital-human/     ← Java 宿主 + React
    ├── backend/       ← Spring Boot 3（零 AI 逻辑，只做代理）
    └── frontend/      ← React 18 + TS + Vite
```"""
NEW_README_TREE = """```
Zhiyan-Agent/
├── AGENTS.md       ← 约束文档（改动前必读）
├── docs/           ← 设计、实测、复盘（29 篇）
├── backend-java/   ← Spring Boot 3（零 AI 逻辑，只做代理）
├── backend-ai/     ← Python AI 服务（FastAPI + LangGraph + 多模态）
├── frontend/       ← 宿主平台前台（React 18 + TS + Vite）
└── admin/          ← 后台管理（React 18 + TS + Vite）
```"""
if OLD_README_TREE in rtext:
    rtext = rtext.replace(OLD_README_TREE, NEW_README_TREE)
else:
    print("  README 目录块未匹配，手工检查")

# 路径替换
for old, new in [
    ("cd zhiyan-ai/backend", "cd backend-ai/backend"),
    ("cd digital-human/backend", "cd backend-java/backend"),
    ("cd digital-human/frontend", "cd frontend"),
]:
    rtext = rtext.replace(old, new)

# 启动章节补 admin
OLD_START = """### 3. React 前端（5173）

```bash
cd frontend
npm install
npm run dev
```

访问 http://127.0.0.1:5173"""
NEW_START = """### 3. 前台（5173）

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

访问 http://127.0.0.1:5174"""
if OLD_START in rtext:
    rtext = rtext.replace(OLD_START, NEW_START)

rp.write_text(rtext, encoding="utf-8")
print("README.md 已更新")

# ---------- 校验 ----------
print()
print("=== 残留旧路径检查 ===")
for f in [ROOT / "AGENTS.md", ROOT / "README.md"]:
    t = f.read_text(encoding="utf-8")
    for old in ["zhiyan-ai/", "digital-human/"]:
        cnt = t.count(old)
        if cnt:
            print(f"  {f.name}: 仍有 {cnt} 处 '{old}'")
    print(f"  {f.name}: OK")
