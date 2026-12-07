# AI 对话功能优化设计：持久记忆 + 失败兜底 + 现代化 UI

> 日期：2026-12-07
> 状态：设计已确认，待实施
> 关联：`frontend/src/pages/AssistantPage.tsx`、`frontend/src/components/CourseAIAssistant.tsx`、
> `backend-ai/backend/app/api/chat.py`、`backend-ai/backend/app/agent/llm.py`、
> `backend-ai/backend/app/memory/store.py`

---

## 1. 背景与问题

项目有两个 AI 对话入口：

| 入口 | 文件 | 定位 |
|---|---|---|
| 跨课程助手 | `frontend/src/pages/AssistantPage.tsx` | 检索所有课程、笔记、画像 |
| 课程旁听助手 | `frontend/src/components/CourseAIAssistant.tsx` | 锁定当前播放节点，回答「这里讲的什么」 |

用户反馈三个问题：

1. **没有上下文持久记忆**：前端只用 `sessionRef = useRef(null)` 在内存记 session id，刷新即丢；无会话列表、无历史恢复 UI。
2. **没有失败兜底**：`llm.py` 仅 `max_retries=1`；`chat.py` 异常直接发 `error` 事件；前端只显示红条，无重试、无降级、无断线提示。
3. **UI 不够现代化**：自研 Tailwind 组件功能齐全（思考链折叠、工具卡片、引用、存笔记），但视觉与交互是通用风格。

### 关键事实（现状核查）

- 后端**已有持久化能力**：`memory/store.py` 有 `sessions / messages / summaries / profile` 四张表；
  `chat.py` 已接收 `session_id`、落库消息、生成摘要与画像；LangGraph 配了 SqliteSaver checkpointer。
- 问题根因主要在**前端没接**后端 sessions API，而非后端缺能力。
- 失败兜底三层都弱：框架级 retry 太单薄，无模型降级，UI 错误态不可操作。

---

## 2. 目标与非目标

### 目标

- 刷新页面能恢复上次对话；可新建/切换/删除会话。
- 主模型失败时自动重试并显式降级到备用模型，用户可一键重试失败消息。
- 对话 UI 现代化，两个入口视觉与交互统一，且保留项目特色（时间轴引用、存笔记）。

### 非目标（YAGNI）

- 不改 Python Agent 图逻辑，不动 LangGraph checkpointer。
- 不做多设备同步（后端已按 `user_id` 隔离，本机 localStorage 恢复即可）。
- 不做多模型同时应答投票、不做本地小模型静默兜底（项目红线：失败不静默掩盖）。

---

## 3. 架构与边界

```
┌─ AssistantPage / PlayerPage ───────────────┐
│  <ChatPanel mode="summary" | "course"      │
│            courseId seconds ... />          │
└──────────────────┬─────────────────────────┘
                   │
┌──────────────────▼─────────────────────────┐
│ ChatPanel（UI 层，assistant-ui primitives） │
│  + 自定义 part 渲染（thinking/工具/引用）     │
└──────────────────┬─────────────────────────┘
                   │ ExternalStoreRuntime
┌──────────────────▼─────────────────────────┐
│ chatRuntime + transport（状态层）            │
│  · SSE 事件 → assistant-ui message parts    │
│  · session 列表/切换/持久化                  │
│  · send message + 重试/降级兜底              │
└──────────────────┬─────────────────────────┘
                   │ fetch SSE
        /api/ai/... → Spring Boot(8081) → Python(8000)
```

| 层 | 职责 | 本次改动 |
|---|---|---|
| 后端 Python | 会话/消息/摘要存储、Agent 图、SSE 产出 | 补 sessions HTTP 路由、错误码标准化、模型降级链 |
| 前端 runtime | 会话管理、SSE 解析、重试兜底 | **新增核心层** |
| UI 层 | assistant-ui primitives + 自定义 part | **重做** |

边界原则：两个入口页只传参数，不再各自维护 300 行消息处理逻辑。

---

## 4. 会话持久化（前端记忆）

### 4.1 数据模型

```ts
interface ChatSession {
  id: string;
  title: string;
  courseId: string;
  updatedAt: number;
  messageCount: number;
}
```

### 4.2 存储分层

| 数据 | 存储位置 | 理由 |
|---|---|---|
| 消息正文 / 引用 / 工具调用 | 后端 SQLite（已有） | 权威数据源，可检索 |
| 当前会话 id | localStorage（按 `user_id + mode` 隔离 key） | 刷新恢复「上次聊到哪」 |
| 会话列表 | 后端 API（新增 list 接口） | 新建/切换/重命名/删除 |
| 摘要 / 画像 | 后端 SQLite（已有） | 长期记忆，不搬前端 |

### 4.3 后端 HTTP 路由（核查修正）

**Python 侧已完整存在**（`backend-ai/backend/app/api/sessions.py`）：
```
GET    /api/sessions                     列出当前用户会话
POST   /api/sessions                     新建会话
GET    /api/sessions/{id}/messages       拉某会话历史消息
DELETE /api/sessions/{id}                删除会话
```
`user_id` 从 `X-User-Id` 头取。底层函数 `create_session / add_message / list_messages / delete_session / list_sessions` 在 `memory/store.py` 已存在。

**真正缺的是 Java 代理层**：`ZhiyanAiController` 当前没有 `/api/ai/sessions/**` 路由，需在 `ZhiyanService` 已有 `get/post/delete` 转发能力上补 4 个代理方法：
```
GET    /api/ai/sessions                  → /api/sessions
POST   /api/ai/sessions                  → /api/sessions
GET    /api/ai/sessions/{id}/messages    → /api/sessions/{id}/messages
DELETE /api/ai/sessions/{id}             → /api/sessions/{id}
```

### 4.4 恢复流程

```
应用启动 → 读 localStorage[chat:session:{mode}:{userId}]
  ├─ 有 id → GET sessions/{id}/messages → 还原成 assistant-ui messages
  └─ 无 id → 新会话空态
切换会话 → 更新 localStorage → 重新拉历史
发送消息 → meta 事件返回 session_id → 写回 localStorage
```

### 4.5 并发保护

切会话时若正在 streaming，先 abort 再切，避免旧会话 token 落到新会话。

---

## 5. 失败兜底策略

### 5.1 后端：重试 + 模型降级链

- 在 `llm.py` 增加 `get_chat_model_with_fallback()`：主模型失败时按配置候选链逐个尝试
  （示例：`trae/deepseek-v4.1-flash` → `our-free-model/deepseek-v4.1-flash-free` → `trae/DeepSeek-V4-Flash`）。
- 仅对**可重试错误**降级：超时、429、5xx、连接错误；401/403（key 错）不重试。
- 指数退避：第 1 次 0.5s、第 2 次 1s，最多 2 次重试。
- 降级时 SSE 发 `fallback` 事件显式告知用户，不静默。

### 5.2 前端 transport：自动重试 + 断线提示

- 网络层 `fetch` 失败（非用户 abort）：指数退避自动重试 2 次。
- 收到 `error` 事件按错误码分流：
  - `agent_error` / `timeout` → 显示「重试」按钮（一键重发当前消息）。
  - `auth` / `quota` → 明确文案，不自动重试。
- SSE 流中断但未收到 `done`：标记消息为「连接中断，可重试」，保留已生成部分内容。

### 5.3 UI：可操作错误态

- 错误消息气泡下方带「重试」按钮，重发该条消息（复用同一 session）。
- 顶部服务状态条：模型降级、服务不可用时给非阻塞提示（toast/banner），不吞错误。

### 5.4 不静默原则

降级是**显式告知**的，不是偷偷换模型假装成功。不做本地小模型兜底（项目红线）。

### 5.5 可测性

写 mock 脚本模拟主模型 429 / 超时，验证降级链与重试次数（零成本，类似现有 `test_retry_mock.py`）。

---

## 6. UI 改造与 assistant-ui 接入

### 6.1 依赖选型（已验证）

- `@assistant-ui/react@0.15.38`，peer 为 `react: ^18 || ^19`，**兼容当前 React 18.3.1**，无需升级 React/Tailwind。
- 只用 primitives + 自己的 Tailwind 3 样式，不用其 CLI 模板（避免 Tailwind 4 / shadcn 迁移）。
- 可能补 `@assistant-ui/react-markdown` 用于 markdown part，实施时确认。

### 6.2 接入结构

```
<AssistantRuntimeProvider runtime={chatRuntime}>
  <Thread>
    <Thread.Messages>
      <Message>
        <Message.Part partType="text">       → AssistantMarkdown
        <Message.Part partType="reasoning">  → 思考过程折叠（自定义）
        <Message.Part partType="tool">       → 工具卡片
        <Message.Part partType="citation">   → 引用角标 + 时间轴跳转
      </Message>
    </Thread.Messages>
    <Composer>
      <Composer.Input/>
      <Composer.Submit/>
    </Composer>
  </Thread>
</AssistantRuntimeProvider>
```

### 6.3 SSE → parts 映射

| SSE 事件 | assistant-ui part | 渲染 |
|---|---|---|
| `token` | `text`（增量 append） | Markdown 流式 |
| `thinking` | `reasoning` | 可折叠「思考过程」 |
| `tool_call` / `tool_result` | `tool` | 工具卡片 |
| `citations` | 自定义 `citation` part | 引用角标 + 跳转 |
| `error` | 消息级 error 状态 | 错误气泡 + 重试按钮 |

### 6.4 视觉方向

- **布局**：跨课程页 = 左侧会话列表抽屉 + 中间对话 + 右侧课程范围栏（三栏）；播放页旁听 = 右侧窄栏，内部用同样 Message/Composer 原语。
- **风格**：沿用项目配色变量（accent/primary），增加消息操作栏（复制/存笔记 hover 显现）、更舒展行距与气泡圆角、思考链渐变状态、工具调用时间徽标、骨架屏空态。
- **动效**：消息入场 stagger、流式光标、状态过渡（CSS-only，少而精）。
- **特色保留**：时间轴引用跳转、存为笔记、节点上下文条，映射到自定义 part，不被通用 UI 吞掉。

### 6.5 两个入口复用

抽 `ChatPanel` 一个组件：
- `mode="summary"`：跨课程助手。
- `mode="course"`：播放页旁听，多传 `courseId / seconds / onSeek`。

共用 runtime 与 UI；旁听特有的节点上下文条作为 slot 插入。

### 6.6 风险与回退

若某自定义 part 在 assistant-ui 里扩展成本高，允许**局部降级**：该 part 用普通 React 组件渲染，不强行套原语。核心 Thread/Composer 仍用 assistant-ui。

---

## 7. 实施阶段建议（供 writing-plans 细化）

| 阶段 | 内容 | 验证 |
|---|---|---|
| P1 | Java 代理补 sessions 路由（Python 已有）+ 错误码标准化 | curl 验证 list/messages/delete |
| P2 | 后端模型降级链 + mock 测试 | 模拟 429 验证降级与重试次数 |
| P3 | 前端 chatRuntime（ExternalStore + SSE adapter + 会话持久化） | 刷新恢复、切换会话、自动重试 |
| P4 | ChatPanel UI（assistant-ui primitives + 自定义 part + 视觉） | 两入口视觉一致、特色功能保留 |
| P5 | 端到端联调 + 回归 | 两个入口完整流程走通 |

---

## 8. 验收清单

- [ ] 刷新跨课程助手页面，上次对话历史恢复。
- [ ] 可新建 / 切换 / 删除会话，切换时 streaming 正确 abort。
- [ ] 主模型 429 时自动重试并显式降级，用户看到 fallback 提示。
- [ ] 失败消息气泡有「重试」按钮，点击复用同一 session 重发。
- [ ] 两个对话入口使用统一 ChatPanel，视觉现代且交互一致。
- [ ] 时间轴引用跳转、存为笔记、节点上下文条功能保留。
- [ ] React 18 未升级，构建通过（`npx tsc --noEmit`）。
- [ ] mock 脚本验证降级链与重试次数。
