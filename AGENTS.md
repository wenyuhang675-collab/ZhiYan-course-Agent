# AGENTS.md — Zhiyan-Agent 约束文档

> 本文件是**单点事实源**：所有 agent（含人类协作者）在改动本仓库前必须先读。
> 规则只写「禁止什么」和「判据是什么」，不写「建议」。
> 最后更新：2026-12-09

---

## 一、仓库结构（唯一事实）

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

### 代码检索优先级

需要**了解或定位**代码时，先查 `repomix-output.md`（仓库根），再读真实文件。
它把四个工程合并成单文件，一次检索就能拿到跨工程上下文，比逐目录翻快一个量级。

| 场景 | 做法 |
|---|---|
| 不知道某功能在哪实现、有哪些调用方 | 在 `repomix-output.md` 里 grep，定位到文件路径与行号 |
| 想快速通读某个模块的实现 | 同上，包内为核心源码全文 |
| **准备修改某个文件** | **打开真实文件**，快照只用于定位 |

**禁止**：把 `repomix-output.md` 当唯一事实源写代码 —— 它是**快照**，生成之后的任何改动都不会体现在里面。

**必须**：改过业务代码后重新生成快照，否则下一个 agent 会照着旧代码定位。

| 改动范围 | 是否重生成 |
|---|---|
| `backend-ai/` `backend-java/` `frontend/` `admin/` 的源码 | **必须**，提交前生成 |
| 只改 `docs/`、`AGENTS.md`、`README.md`、配置文件 | 不需要 |

**判据**：快照生成后只要有任何源码文件被改动，它就过期了；「代码改完但快照没更新」等同留下一份错误地图。

生成命令（仓库根，读取 `repomix.config.json`，覆盖 `repomix-output.md`）：

```bash
npx repomix
```

**不要**手改 `repomix-output.md`，也不要传 `-o` / `--style` 覆盖配置 —— 目标是每次产出同一种文件。
`repomix.config.json` 已固化：输出 `.md`、带行号、大目录（`.venv` `node_modules` `target` `data/models` 等）排除、
`docs/` `scripts/` `eval_out/` `db/` `tests/` 只留目录结构（省 token，正文去读真实文件）。

大小仅供估算：最近一次生成 222 文件 / 31406 行 / 1256 KB（2026-12-09 09:56）。
- 已列入 `.gitignore`，不进版本库


---

## 二、架构红线（不可违反）

### 红线 1：Java 侧零 AI 逻辑

| 允许 | 禁止 |
|---|---|
| 课程 UUID ↔ 标识映射 | 写检索逻辑 |
| SSE 原样透传（逐块 flush） | 写 prompt / 调模型 |
| 鉴权（JWT → X-User-Id） | 存知识点业务数据 |
| 字段命名兼容（snake ↔ camel） | 实现 RAG / Agent |

**判据**：如果改一个检索参数（如 top_k）需要动 Java 代码，说明违反。

### 红线 2：AI 逻辑唯一实现在 `backend-ai/`

所有解析、检索、智能体、记忆逻辑**只在 Python 侧**。
Java 重复实现任何一条，即为违规。

### 红线 3：知识库 key = 平台课程 UUID

- `video_courses.id`、`video_nodes.course_id`、Chroma metadata `course_id`
- **全部使用 `ai_pp.courses.id`（UUID）**
- `courses.code` 只是 URL 友好标识，**不参与知识库寻址**

**判据**：任何用 `code` 或 slug 去查知识点的代码，即为违规。

### 红线 4：解析失败不回退本地

`PARSE_MODE=cloud` 时，云端失败**直接标 FAILED**，不自动降级到本地 OCR/ASR。

**理由**：本地 ASR 在 CPU 上 319 秒，回退会把「失败」变成「慢 10 倍的成功」，掩盖真实问题。

---

## 三、大文件规则（GitHub 硬限制）

### 绝对禁止提交

| 类型 | 路径 | 体积 | 原因 |
|---|---|---|---|
| 本地模型 | `backend-ai/backend/app/data/models/` | 4.5 GB | 可从 HuggingFace/ModelScope 重新下载 |
| 虚拟环境 | `**/.venv/` | 2.5 GB | `uv pip install -r requirements.txt` 重建 |
| 上传视频 | `backend-ai/backend/app/data/uploads/` | 158 MB | 从原始素材重新上传 |
| 解析产物 | `backend-ai/backend/app/data/assets/` | 399 MB | 重新解析生成 |
| 课程视频 | `backend-java/backend/videos/` | 192 MB | 单文件最大 87MB，接近 GitHub 100MB 红线 |
| 前端依赖 | `**/node_modules/` | 201 MB | `npm install` 重建 |

**判据**：`git ls-files | xargs ls -la | sort -k5 -n | tail` 中不应出现 >5MB 的文件。

### 硬限制

- **单文件 > 100MB：GitHub 直接拒绝推送**（不可绕过，需 LFS 或重写历史）
- **仓库总量建议 < 1GB**（当前约 60MB，健康）

### 自检命令

```bash
# 检查是否误提交大文件（>5MB）
cd Zhiyan-Agent
git ls-files -z | xargs -0 du -h 2>/dev/null | sort -rh | head -20
```

---

## 四、数据库规则

### 两个数据库，不要混淆

| 库 | 位置 | 存什么 | 谁管 |
|---|---|---|---|
| MySQL `ai_pp` | `localhost:3306` | 用户、课程、小节、解析任务 | Java 宿主 |
| SQLite `zhiyan.db` | `backend-ai/backend/app/data/` | 知识点、笔记、会话、画像 | Python 服务 |

**禁止**：
- ❌ 在 MySQL 里存知识点（`video_nodes` 属于 SQLite）
- ❌ 在 SQLite 里存用户表（用户属于 MySQL）
- ❌ 跨库 join（当前架构不支持，需要时走 API）

### 表结构变更必须同步

改表结构时，**三处都要改**：
1. SQL 迁移脚本（`backend-ai/backend/scripts/migrate_*.sql` 或 Java `db/migration/`）
2. Java 实体（`backend-java/backend/src/main/java/.../model/`）
3. Python 数据访问（`backend-ai/backend/app/*/store.py`）

**判据**：只改一处，会在联调时报 `Unknown column`。

---

## 五、解析防重复（三层闸门，不可绕过）

对同一课程触发解析时，必须依次通过：

| 层 | 机制 | 违规表现 |
|---|---|---|
| ① 数据层 | `course_sections.video_url` 全局唯一 | 一个视频绑两个课程 |
| ② 任务层 | 同课程只能有一个 QUEUED/RUNNING（`PESSIMISTIC_WRITE`） | 并发两个解析互相覆盖 |
| ③ 应用层 | 重解析须带 `expectedVersion`，不匹配返回 409 | 静默覆盖上一次结果 |

**禁止**：直接调 `replace_nodes()` 而不经过 `ParseJobService`。

---

## 六、多模态解析规则

### 模型与限制（实测值，2026-12-03）

| 项 | 值 | 备注 |
|---|---|---|
| 可用模型 | `qwen3-vl-plus` | `qwen-vl-max` 返回 404 |
| 单文件上限 | 100 MB / 1 小时 | DashScope 限制 |
| 上传凭证有效期 | **5 分钟** | 上传后必须立刻分析 |
| video_tokens | 6 分钟后封顶约 12 万 | **分段不省钱**，只会 4 倍浪费 |
| 单课成本 | 约 ¥0.25 | 按 12 万 token 估算 |
| 单课耗时 | 47 秒（无缓存）/ 0.06 秒（缓存命中） | 本地管线 420 秒 |

### 禁止的优化

- ❌ **调 fps**：实测无效，传了反而贵 5~7%
- ❌ **分段省钱**：每段都要重付 12 万 token
- ❌ **本地路径直接传**：DashScope 云端读不到，必须先走 `check_and_upload_local`

### 必须的处理

- ✅ 输出提示词要求**顶层数组**，不要 `{"nodes":[...]}`（后者易截断）
- ✅ 时间轴兜底：首节点归零、末节点补到视频结尾
- ✅ 结果缓存：键 = `sha256(文件) + sha256(提示词) + 模型名`

---

## 七、代码规范

### Python

- 类型标注：所有公开函数必须有参数与返回类型
- 日志：用 `logging.getLogger("zhiyan.xxx")`，不用 `print`
- 异常：捕获后必须**记录原因**，禁止空 `except: pass`
- 中文注释：解释「为什么」，不解释「做什么」

### Java

- **Java 17**（pom 里 `java.version=17`，`maven-compiler-plugin` 用 `release 17`）
- 异常：业务错误抛 `BusinessException(status, message)`
- DTO：显式 `@JsonProperty("snake_case")`，不依赖全局 Jackson 配置
- 日志：`@Slf4j`，占位符用 `{}`

#### ⚠️ 构建配置红线（2026-12-03 踩过的坑）

`pom.xml` **必须继承 `spring-boot-starter-parent`**，否则 `<java.version>`
属性完全不生效，`maven-compiler-plugin` 会退回默认的 **Java 8**。

判据：编译后检查 class 文件版本

```bash
# Java 17 应该是 major=61，Java 8 是 52
# 用 PowerShell
$b = [System.IO.File]::ReadAllBytes("target/classes/com/digitalhuman/DigitalHumanApplication.class")
$b[6]*256 + $b[7]     # 61 = Java 17
```

或者看编译日志里有没有 `javac [debug release 17]`。

**曾经的症状**：写 `switch` 表达式报「-source 8 中不支持 switch 表达式」，
以为是代码问题，实际是 pom 配置问题。

### 通用

- 文件编码：**UTF-8 无 BOM**（BOM 会导致脚本静默失败）
- 换行：LF（`.gitattributes` 约束）
- 提交信息：`<type>: <中文描述>`，type ∈ feat/fix/docs/refactor/test/chore

---

## 八、提交前自检清单

```bash
# 1. 没有大文件（>5MB 需审查）
git ls-files -z | xargs -0 du -h 2>/dev/null | sort -rh | head -10

# 2. 没有密钥
git diff --cached | grep -iE "sk-|api[_-]?key|password\s*=" || echo "OK"

# 3. Python 语法
cd backend-ai/backend && python -m compileall -q app/

# 4. Java 编译
cd backend-java/backend && mvn -q compile -DskipTests

# 5. 前端类型检查（两个工程都要）
cd frontend && npx tsc --noEmit
cd ../admin && npx tsc --noEmit

# 6. 改过业务代码 → 重新生成代码检索快照（见「一、代码检索优先级」）
#    只改 docs/ AGENTS.md README.md 可跳过
npx repomix
```

**全绿才允许提交。**

---

## 九、服务启动（本地开发）

| 服务 | 端口 | 命令 | 目录 |
|---|---|---|---|
| Python AI 服务 | 8000 | `uvicorn app.main:app --port 8000` | `backend-ai/backend` |
| Spring Boot | 8081 | `mvn spring-boot:run` | `backend-java/backend` |
| Vite 前端 | 5173 | `npm run dev` | `backend-java/frontend` |

**代理顺序**（`vite.config.ts`）：`/api/assets` → `:8000` 必须排在 `/api` → `:8081` **之前**。

**判据**：顺序错了，资产接口会 404 或 403。

---

## 十、环境变量（不进 git）

`backend-ai/backend/.env`：

```ini
# 本地 LLM 网关（OpenAI 兼容）
LLM_BASE_URL=http://127.0.0.1:8326/v1
LLM_API_KEY=
LLM_MODEL=

# 多模态（DashScope）
DASHSCOPE_API_KEY=          # 必填，否则云端解析不可用
DASHSCOPE_VL_MODEL=qwen3-vl-plus
PARSE_MODE=cloud            # cloud | local
```

**禁止**：把 key 写进代码、文档、commit message。

---

## 十一、文档维护规则

| 文档 | 位置 | 何时更新 |
|---|---|---|
| 本文件 | `AGENTS.md` | 架构红线变化时 |
| 快速上手 | `README.md` | 启动方式变化时 |
| 设计决策 | `docs/NN-*.md` | 新增设计时，按序号递增 |
| 实测数据 | 同上（如 `25-多模态实测报告.md`） | 每次实测后追加 |

**禁止**：在根目录堆叠零散 md。文档统一放 `docs/`。

### 文档命名

`NN-主题.md`，NN 从 01 递增，不重复、不跳号。

---

## 十二、当前已知缺口（诚实清单）

| 缺口 | 影响 | 状态 |
|---|---|---|
| ~~后台上传视频接口未实现~~ | ~~后台无法传视频~~ | **已完成**（2026-12-03） |
| ~~前台 `MyVideosPage` 未删~~ | ~~上传入口仍在前台~~ | **已完成**（2026-12-03） |
| ~~`/api/admin/**` 只要求登录~~ | ~~任何登录用户都能进后台~~ | **已完成**（三角色） |
| ~~前台未过滤下架课程~~ | ~~下架课程在 `/api/courses` 仍可见~~ | **已完成**（2026-12-03） |
| ~~删除课程不清理知识点~~ | ~~SQLite/Chroma 残留孤儿数据~~ | **已完成**（2026-12-03） |
| ~~知识点不支持人工校对~~ | ~~只能看不能改~~ | **已完成**（2026-12-03） |
| 逐字讲解原文丢失 | 云端只给要点，非逐字转写 | 已知取舍 |
| 节点粒度偏粗 | answer_relevancy 0.621 | 待按小标题切分 |
| ~~解析是同步阻塞~~ | ~~并发无上限~~ | **已完成**（队列，2026-12-03） |
| ~~资产文件不随课程删除~~ | ~~积累垃圾文件~~ | **已完成**（可手动清理，2026-12-03） |
| 队列是单机内存态 | 多机部署会重复出队 | 待做分布式锁 |

---

## 十三、解析任务队列（2026-12-03）

### 为什么需要

改造前 `@Async` 直接执行，**Spring Boot 默认线程池无上限**：

- 10 个人同时点解析 = 10 个并发云端调用，容易触发限流
- 每个任务占一个线程空转轮询最多 20 分钟
- 服务重启后 `RUNNING` 任务永久卡住，用户看到「解析中」永不结束

### 架构

```
EDITOR 上传 → createJob 建 QUEUED 任务
                        ↓
   ParseQueueScheduler @Scheduled 每 5 秒扫描：
     ① recoverStale()   回收卡死任务（心跳超时 → 重新排队）
     ② running < maxConcurrent 时 claimNext() 取队首
     ③ 提交到固定线程池（大小 = maxConcurrent）
                        ↓
   ParseExecutor.runJob()：触发云端 → 轮询 → 刷心跳 → READY/FAILED
                        ↓
   失败 → retryOrGiveUp() → 还有额度就重新排队，否则 FAILED
```

### 配置

```yaml
parse:
  queue:
    max-concurrent: 2          # 同时解析几个
    max-attempts: 3            # 失败重试上限（含首次）
    stale-timeout-minutes: 30  # 心跳超时判定
    scan-interval-ms: 5000     # 扫描间隔
    job-timeout-minutes: 20    # 单任务最长执行时间
```

### 三个必须知道的实现细节

#### ① 事务方法必须拆到独立 Bean

**踩过的坑**：一开始把 `@Transactional` 方法放在 `ParseQueueScheduler` 里，
由同类的 `@Scheduled` 方法直接调用 —— **Spring AOP 代理不生效**（自调用），
带悲观锁的查询报：

```
InvalidDataAccessApiUsageException:
Query requires transaction be in progress, but no transaction is known to be in progress
```

**原因**：`@Transactional` 靠动态代理实现，只有**跨 Bean 调用**才经过代理。

**修法**：拆出 `QueueTransactionalOps` 专门放事务方法。

#### ② 出队必须加悲观锁

```java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("select j from ParseJobEntity j where j.status = 'QUEUED' order by j.createdAt asc")
List<ParseJobEntity> findQueueHeadForUpdate(Pageable pageable);
```

不加锁的话，多个 worker 同时扫描会拿到同一条任务，
导致**同一任务被并行执行两遍**（重复烧钱 + 数据竞争）。

#### ③ 卡死检测必须用原生 SQL

**踩过的坑**：实体字段是 `OffsetDateTime`，JDBC URL 配了
`serverTimezone=Asia/Shanghai`。Hibernate 写入时按本地时间存（15:09），
读取时又按 UTC 解释（15:09Z），时间比较**差 8 小时** ——
表现为「卡死任务永远检测不到」。

**修法**：用 `nativeQuery` 在 SQL 层比较，不经过 Java 侧转换：

```java
@Query(value = "SELECT * FROM parse_jobs WHERE status = 'RUNNING' "
             + "AND (heartbeat_at IS NULL "
             + "     OR heartbeat_at < DATE_SUB(NOW(), INTERVAL :minutes MINUTE))",
       nativeQuery = true)
```

### 实测

**并发上限（4 任务 / 上限 2）**：

```
0.0s  running=0 queued=4   ← 4 个入队
2.4s  running=2 queued=2   ← 只跑 2 个
4.7s  running=0 queued=2   ← 前 2 个完成
7.5s  running=2 queued=0   ← 后 2 个开始
9.6s  running=0 queued=0   ← 全部完成
```

**卡死恢复**：

```
2s   RUNNING  attempt=1        ← 初始卡死
4s   attempt=2 QUEUED          ← 心跳超时，重新排队
6s   QUEUED   RETRY_WAITING    ← 重试
10s  FAILED   attempt=3        ← 重试耗尽
```

---

## 十四、资产文件清理（2026-12-03）

### 问题

后台删课程时只删 MySQL + 知识点，**不会删上传的视频文件**。
跑一段时间 `data/uploads/` 和 `data/assets/` 会积累大量垃圾。

实测一次清理释放 **1012 MB**（uploads 613MB + assets 398MB）。

### 四类孤儿

| 类型 | 说明 | 处理 |
|---|---|---|
| `orphan_dirs` | 磁盘有目录但 DB 无记录 | 删目录 |
| `empty_dirs` | 空目录 | 删目录 |
| `orphan_assets` | 资产绑定的课程已被删除 | 删记录 + 文件 |
| `missing_files` | DB 有记录但磁盘文件丢失 | 仅报告，需人工判断 |

### 接口

```
GET  /api/admin/assets/orphans                预览（只读）
POST /api/admin/assets/orphans/clean          执行（默认 dryRun=true）
POST /api/admin/assets/orphans/clean?dryRun=false&confirm=true   真正删除
```

**双重确认**：`dryRun=false` 必须同时传 `confirm=true`，否则返回 400。
清理是破坏性操作，默认走预览 —— 防止误调接口把有用数据删了。

**为什么 Java 要传 `course_ids`**：Python 不连 MySQL，
必须由 Java 把当前有效课程 id 传过去，Python 才能判断哪些资产是孤儿。

### 三个踩过的坑

#### ① 路由顺序：静态路径必须在动态路径之前

```python
@router.get("/{aid}")        # ← 写在前
@router.get("/orphans")      # ← 写在后，永远匹配不到
```

FastAPI 按注册顺序匹配，`/orphans` 被当成 `aid` 参数吃掉，返回 404。

**修法**：`/orphans` 必须写在 `/{aid}` 之前。

#### ② SQL 漏字段导致静默失败

`scan_orphans` 里写 `r["course_id"]`，但 SELECT 没查这个字段
→ KeyError → 被上层 `except` 吞掉 → 返回 0 个孤儿。

**教训**：批量检测类函数，SQL 字段要和后续代码用的完全对齐。
这种错误不会报错，只会「检测结果为空」，最难查。

#### ③ `delete_asset` 的 owner 过滤

`delete_asset(aid)` 的 `owner_user_id` 默认 `"local"`，
但资产多是上传时用 `"admin"` 创建的 → 查不到 → 删不掉。

**修法**：清理是系统级操作，传 `owner_user_id=None` 绕过单用户过滤。

> 这个坑和「坑 16」是同一个根因：**默认值 `"local"` 在多用户场景下总会出问题**。

### assets 目录里的大文件

`assets/{aid}/` 下有两类内容：

| 文件 | 大小 | 是否可删 |
|---|---|---|
| `frames/*.png` | 几百 MB（758 张） | ✅ 本地管线抽帧，云端模式不用 |
| `audio.wav` | 几十 MB | ✅ 本地管线音频，云端模式不用 |
| `nodes.json` | 几十 KB | ❌ 解析结果，保留 |
| `*_cache.json` | 几 KB | ❌ 中间缓存，保留 |

实测 `27d926b22460` 的 assets 目录有 762 文件 / 286MB，
其中 99.99% 是抽帧和音频，清理后只剩 0.1MB。

---

## 十五、内容状态机（2026-12-03）

### 课程审核状态

```
PENDING（待审核）
  ├─ OPERATOR 通过 → APPROVED（前台可见，可解析）
  └─ OPERATOR 驳回 → REJECTED（需重新上传）

APPROVED
  └─ OPERATOR 下架 → OFFLINE（前台不可见，数据保留）
       └─ 重新上架 → APPROVED
```

### 前台可见性规则

`GET /api/courses` **只返回 `APPROVED` 的课程**。

```java
// CourseService.getAllCourses()
courseRepository.findByReviewStatusOrderBySortOrderAscCreatedAtDesc(
        CourseEntity.REVIEW_APPROVED)
```

**为什么这很重要**：之前直接 `findAll()`，导致下架功能完全失效 ——
运营点了「下架」，用户还是能看到。

未审核课程的详情页返回 **400/404**（不是 403）——
不暴露「这个 id 存在但你看不到」。

### 删除课程的数据一致性

删除必须清理三处，**顺序不能反**：

```
① MySQL      courses + course_sections          （先）
② SQLite     video_courses + video_nodes
③ Chroma     该课程的向量索引
```

**为什么先删 MySQL**：如果先删知识库、后删 MySQL 失败，会出现
「课程还在但知识点没了」—— 用户点进去空白，这是**对用户可见的故障**。
反过来是「课程没了但知识点还在」，最多留垃圾数据，不影响使用。

Python 删除失败**不阻断**主流程，只记 WARN —— 课程该删还是要删。

### 知识点人工校对

只允许改 4 个字段：

| 允许 | 不允许 | 为什么 |
|---|---|---|
| `title` | `start` / `end` | 时间轴改了播放器会跳错位置 |
| `summary` | `terms` | 从视频提取，人工改容易失真 |
| `key_points` | `narration` | 同上 |
| `visual_relations` | `course_id` | 归属不能改 |

改动写 `edited_at` 时间戳，区分「机器产出」和「人工修订」。
改完**自动重建该课程索引**，否则检索还是旧内容。

权限：`ADMIN` / `OPERATOR`（EDITOR 不能改）。

---

## 十四、角色与权限

### 三角色

| 角色 | 标识 | 职责 |
|---|---|---|
| **管理员** | `ADMIN` | 全部权限：用户/角色管理、大课程增删、课程删除、审核、解析 |
| **运营** | `OPERATOR` | 审核上传内容、触发解析、下架 |
| **后台用户** | `EDITOR` | 上传视频、编辑课程信息、维护小节 |

**默认角色 `EDITOR`**（最小权限）。新注册用户需要管理员手动提权。

### 核心业务流程

```
① EDITOR 建课程 + 上传视频
   courses.review_status = PENDING

② OPERATOR 审核
   ├─ 通过 → APPROVED（可触发解析，前台可见）
   └─ 驳回 → REJECTED（需重新上传，必填原因）

③ OPERATOR 触发解析
   解析完成后前台可见

④ OPERATOR 可下架
   OFFLINE（前台不可见，数据保留，可重新上架）
```

### 为什么「审核后才能解析」

解析一次约 **¥0.25**。若任何后台用户都能直接触发，误传 100 个垃圾视频就是 ¥25。
**把成本闸门放在人工审核之后。**

### 权限矩阵（关键部分）

| 操作 | ADMIN | OPERATOR | EDITOR |
|---|:---:|:---:|:---:|
| 用户管理 / 改角色 | ✅ | ❌ | ❌ |
| 新建/删除大课程 | ✅ | ❌ | ❌ |
| 删除课程 | ✅ | ❌ | ❌ |
| 审核通过/驳回/下架 | ✅ | ✅ | ❌ |
| 触发解析 / 取消任务 | ✅ | ✅ | ❌ |
| 新建课程 / 上传视频 | ✅ | ✅ | ✅ |
| 编辑课程描述 / 小节 | ✅ | ✅ | ✅ |
| 查看知识点 | ✅ | ✅ | ✅ |

### 实现要点

**① 角色从数据库实时读取，不从 JWT claim 读**

```java
// UserDetailsServiceImpl：每次请求按 users.role 重建权限
.authorities(buildAuthorities(user.getRole()))
```

好处：改角色**立即生效**，不用等 token 过期。
JWT 里的 `role` claim 仅供前端显示菜单，**不作为鉴权依据**。

**② ADMIN 自动拥有下级权限**

```java
if (ADMIN) {
    list.add(ROLE_EDITOR);
    list.add(ROLE_OPERATOR);
    list.add(ROLE_ADMIN);
}
```

这样 SecurityConfig 里不用到处写 `hasAnyRole("ADMIN","OPERATOR")`。

**③ 401 与 403 必须区分**

| 状态码 | 含义 | 前端动作 |
|---|---|---|
| 401 | 没登录 / token 失效 | 跳登录页 |
| 403 | 已登录但角色不够 | 提示无权限 |

Spring Security 默认对两者都返回 403，需要显式配置
`authenticationEntryPoint`（401）和 `accessDeniedHandler`（403）。

**④ 角色保护规则**

- 不能改**自己**的角色（防止管理员误把自己降级后没人能改回来）
- 系统至少保留**一个管理员**（降级最后一个管理员会被拒绝）
- 非法角色字符串被白名单拒绝

**⑤ 数据级权限**

角色只控制「能做什么」，还要控制「能对谁做」：

```java
// EDITOR 只能删自己上传的资产
if (role == EDITOR && !asset.getOwnerId().equals(currentUserId)) {
    throw new BusinessException(403, "只能删除自己上传的视频");
}
```

### 数据库变更

```sql
ALTER TABLE users ADD COLUMN role VARCHAR(16) NOT NULL DEFAULT 'EDITOR';
CREATE INDEX idx_users_role ON users(role);

ALTER TABLE courses
    ADD COLUMN review_status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    ADD COLUMN review_note   VARCHAR(1000) NULL,
    ADD COLUMN reviewed_by   char(36) NULL,
    ADD COLUMN reviewed_at   datetime NULL,
    ADD COLUMN owner_id      char(36) NULL;
CREATE INDEX idx_courses_review ON courses(review_status, created_at);
CREATE INDEX idx_courses_owner  ON courses(owner_id);
```

迁移脚本：`backend-ai/backend/scripts/migrate_roles.py`（幂等可重复执行）

### 上传链路的实现要点（2026-12-03）

```
浏览器 --multipart--> Spring(8081) --转发--> Python(8000)
                        |                      |
                        |                      +-- 落盘 app/data/uploads/{aid}/
                        |                      +-- 建 video_assets 记录
                        +-- 校验大小/格式
                        +-- 绑定 course_sections.video_url = asset://{aid}
                        +-- 回填 parse_jobs.file_hash
```

**必须知道的两个坑**（都已修）：
1. `create_asset` 内部会自己生成 id，上传接口必须传 `aid=`，
   否则数据库 id 与磁盘目录名不一致 → 所有 `GET /assets/{id}` 404
2. `GET /api/assets/{aid}` 的 `user_id` 默认 `"local"`，上传用的是 `"admin"`
   → 刚上传就查不到。默认值已改为 `None`（不按用户过滤）

---

## 附录：变更记录

| 日期 | 变更 |
|---|---|
| 2026-12-03 | 建立 monorepo；确立十二条约束；多模态解析替代本地管线 |
| 2026-12-09 | 新增「代码检索优先级」：定位代码先查 `repomix-output.md`；改业务代码后必须重新生成快照（列入提交前自检第 6 步） |
