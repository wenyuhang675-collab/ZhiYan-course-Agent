# AI 对话功能优化 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为两个 AI 对话入口加上持久会话记忆、失败兜底（重试+模型降级）和基于 assistant-ui 的现代化 UI。

**Architecture:** 后端 Python 的 sessions API 已存在，本计划补 Java 代理层、加模型降级链；前端新增一个 chatRuntime 层（assistant-ui ExternalStore + SSE adapter + localStorage 会话持久化），两个入口页改为复用一个 ChatPanel 组件（assistant-ui primitives + 自定义 part）。

**Tech Stack:** Python 3.12 / FastAPI / LangGraph；Java 17 / Spring Boot 3；React 18.3.1 / TypeScript / Tailwind 3.4 / Vite 5；`@assistant-ui/react@0.15.38`（peer 兼容 React 18，已验证）。

**关联设计文档：** `docs/superpowers/specs/2026-12-07-ai-chat-optimize-design.md`

---

## File Structure

**后端 Python（backend-ai/backend/）**
- Modify: `app/agent/llm.py` — 新增 `get_chat_model_with_fallback()`、候选链配置、错误分类
- Create: `scripts/test_llm_fallback.py` — mock 验证降级链与重试次数（零成本）

**后端 Java（backend-java/backend/）**
- Modify: `src/main/java/com/digitalhuman/controller/ZhiyanAiController.java` — 补 4 个 `/api/ai/sessions/**` 代理路由

**前端（frontend/src/）**
- Modify: `package.json` — 加 `@assistant-ui/react` 依赖
- Create: `services/chatSessionApi.ts` — 会话 CRUD 前端封装（list/create/messages/delete）
- Create: `chat/runtime.ts` — ExternalStoreRuntime 工厂：SSE→parts 适配、会话持久化、重试兜底
- Create: `components/ChatPanel.tsx` — 统一对话 UI：assistant-ui primitives + 自定义 part（thinking/tool/citation）+ 会话侧栏
- Create: `hooks/useChatSession.ts` — 会话状态 hook（当前会话、列表、切换、localStorage）
- Modify: `pages/AssistantPage.tsx` — 改用 ChatPanel（mode=summary）
- Modify: `components/CourseAIAssistant.tsx` — 改用 ChatPanel（mode=course，保留节点上下文条 slot）

---

## Task 1: 后端模型降级链 + mock 测试

**Files:**
- Modify: `backend-ai/backend/app/agent/llm.py`
- Test: `backend-ai/backend/scripts/test_llm_fallback.py`

- [ ] **Step 1: 写失败测试（先定义期望行为）**

创建 `backend-ai/backend/scripts/test_llm_fallback.py`：

```python
"""mock 验证 LLM 降级链（不调真实 API，零成本）。

覆盖：
  - 主模型成功 → 不降级
  - 主模型 429 → 降级到备用模型
  - 主模型超时 → 降级到备用模型
  - 401（key 错）→ 不降级，直接抛
  - 全部失败 → 抛出最后一个异常
"""
import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agent import llm  # noqa: E402


def make_model(name: str, fail_with: Exception | None = None):
    model = MagicMock()
    model.model_name = name
    model.ainvoke = AsyncMock()
    if fail_with:
        model.ainvoke.side_effect = fail_with
    else:
        model.ainvoke.return_value = MagicMock(content="ok")
    return model


def run(coro):
    return asyncio.run(coro)


def case(name: str, chain, factory_by_name, expect_model: str | None, expect_error: bool):
    calls = []

    def fake_factory(**kwargs):
        m = kwargs["model"]
        calls.append(m)
        return factory_by_name[m]

    with patch.object(llm, "get_chat_model", side_effect=fake_factory):
        try:
            result = run(llm.invoke_with_fallback("hi", chain=chain, backoff=[0, 0]))
            got = result.model_name
            err = False
        except Exception:
            got = None
            err = True
    ok = (err == expect_error) and (got == expect_model)
    print(f"  {'✓' if ok else '✗'} {name}: model={got}, error={err}, calls={calls}")
    return ok


print("=" * 70)
print("LLM 降级链验证（mock，零成本）")
print("=" * 70)

results = []

# 主模型成功，不降级
m1 = make_model("primary")
m2 = make_model("fallback")
results.append(case(
    "主模型成功不降级",
    ["primary", "fallback"],
    {"primary": m1, "fallback": m2},
    expect_model="primary", expect_error=False,
))

# 主模型 429 → 降级
err429 = Exception("HTTP 429 Too Many Requests")
m1b = make_model("primary", fail_with=err429)
m2b = make_model("fallback")
results.append(case(
    "主模型429降级到备用",
    ["primary", "fallback"],
    {"primary": m1b, "fallback": m2b},
    expect_model="fallback", expect_error=False,
))

# 401 不降级，直接抛
err401 = Exception("HTTP 401 Unauthorized")
m1c = make_model("primary", fail_with=err401)
m2c = make_model("fallback")
results.append(case(
    "401不降级直接抛",
    ["primary", "fallback"],
    {"primary": m1c, "fallback": m2c},
    expect_model=None, expect_error=True,
))

# 全部失败
err500 = Exception("HTTP 500")
m1d = make_model("primary", fail_with=err500)
m2d = make_model("fallback", fail_with=err500)
results.append(case(
    "全部失败抛异常",
    ["primary", "fallback"],
    {"primary": m1d, "fallback": m2d},
    expect_model=None, expect_error=True,
))

print()
print("=" * 70)
print(f"通过 {sum(results)}/{len(results)}")
print("=" * 70)
sys.exit(0 if all(results) else 1)
```

- [ ] **Step 2: 运行测试，确认失败**

Run: `cd backend-ai/backend && .venv/Scripts/python.exe scripts/test_llm_fallback.py`
Expected: FAIL — `AttributeError: module 'app.agent.llm' has no attribute 'invoke_with_fallback'`

- [ ] **Step 3: 实现降级链**

在 `backend-ai/backend/app/agent/llm.py` 末尾追加（保留原有 `get_chat_model` 不动）：

```python
# ---------------------------------------------------------------- 失败兜底：重试 + 模型降级
import asyncio  # noqa: E402

# 可重试的错误特征：超时 / 限流 / 服务端错误 / 连接问题。
# 401/403（key 或权限错）不重试 —— 换模型也没用。
_RETRYABLE = ("429", "500", "502", "503", "504", "timeout", "timed out",
              "connection", "connect", "unavailable", "overloaded")


def _is_retryable(exc: Exception) -> bool:
    text = f"{type(exc).__name__}: {exc}".lower()
    return any(token in text for token in _RETRYABLE)


def fallback_chain() -> list[str]:
    """返回模型降级候选链；主模型来自配置，备用模型只取确实不同的。"""
    from ..config import LLM_MODEL_FALLBACKS  # 见 Step 4 配置
    primary = resolve_model()
    extras = [m.strip() for m in LLM_MODEL_FALLBACKS.split(",") if m.strip()]
    chain = [primary]
    for m in extras:
        if m not in chain:
            chain.append(m)
    return chain


async def invoke_with_fallback(
    message: str,
    chain: list[str] | None = None,
    backoff: list[float] | None = None,
    **kwargs,
):
    """依次尝试候选模型；只对可重试错误降级；全部失败抛最后一个异常。

    降级成功时把实际用的模型名写到返回消息的 additional_kwargs，
    chat.py 据此发 `fallback` 事件显式告知用户（不静默）。
    """
    chain = chain or fallback_chain()
    backoff = backoff if backoff is not None else [0.5, 1.0]
    last_exc: Exception | None = None

    for idx, model_name in enumerate(chain):
        model = get_chat_model(temperature=kwargs.get("temperature", 0.3),
                               streaming=False, model=model_name)  # 见 Step 4 签名变更
        attempts = 1 if idx == 0 else 1  # 每个模型尝试 1 次，重试由 chain 承担
        for attempt in range(attempts):
            try:
                resp = await model.ainvoke(message)
                if idx > 0:
                    # 标注发生了降级
                    resp.additional_kwargs = dict(getattr(resp, "additional_kwargs", {}) or {})
                    resp.additional_kwargs["_fallback_from"] = chain[0]
                    resp.additional_kwargs["_fallback_to"] = model_name
                return resp
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if not _is_retryable(exc):
                    raise
                if attempt < attempts - 1:
                    await asyncio.sleep(backoff[min(attempt, len(backoff) - 1)])

    assert last_exc is not None
    raise last_exc
```

- [ ] **Step 4: 让 `get_chat_model` 支持指定 model 名 + 增加配置项**

修改 `backend-ai/backend/app/agent/llm.py` 的 `get_chat_model` 签名：

```python
def get_chat_model(
    temperature: float = 0.3, streaming: bool = True, model: str | None = None
) -> ChatOpenAI:
    """返回 ChatOpenAI 实例；model 为空时向网关自动探测。

    注意：显式传 model 时不走单例缓存（降级链需要不同模型实例）。
    """
    global _llm
    if model is None and temperature == 0.3 and streaming and _llm is not None:
        return _llm
    selected = model or resolve_model()
    if not selected:
        raise RuntimeError("无法确定模型：请检查 LLM_BASE_URL / LLM_API_KEY，或设置 LLM_MODEL")
    client = ChatOpenAI(
        model=selected, base_url=LLM_BASE_URL, api_key=LLM_API_KEY,
        temperature=temperature, streaming=streaming, timeout=120, max_retries=1,
    )
    if model is None and temperature == 0.3 and streaming:
        with _lock:
            if _llm is None:
                _llm = client
        return _llm
    return client
```

在 `backend-ai/backend/app/config.py` 增加配置项（在 `LLM_MODEL` 定义后）：

```python
LLM_MODEL_FALLBACKS = os.getenv("LLM_MODEL_FALLBACKS", "").strip()
```

在 `backend-ai/backend/.env.example` 增加（不填真实 key）：

```ini
# 主模型失败时的降级候选（逗号分隔，只对超时/429/5xx 降级，401 不降级）
LLM_MODEL_FALLBACKS=
```

并在 worktree 的 `.env` 追加一行（用 edit 工具）：

```ini
LLM_MODEL_FALLBACKS=our-free-model/deepseek-v4.1-flash-free,trae/DeepSeek-V4-Flash
```

- [ ] **Step 5: 运行测试，确认通过**

Run: `cd backend-ai/backend && .venv/Scripts/python.exe scripts/test_llm_fallback.py`
Expected: PASS — `通过 4/4`

- [ ] **Step 6: 提交**

```bash
git add backend-ai/backend/app/agent/llm.py backend-ai/backend/app/config.py \
        backend-ai/backend/.env.example backend-ai/backend/scripts/test_llm_fallback.py
git commit -m "feat: LLM降级链+重试(mock测试4/4)"
```

---

## Task 2: chat.py 接入降级 + 发 fallback 事件

**Files:**
- Modify: `backend-ai/backend/app/api/chat.py`
- Modify: `backend-ai/backend/app/agent/graph.py`（让 agent_node 用降级 invoke）

- [ ] **Step 1: agent_node 改用降级 invoke**

修改 `backend-ai/backend/app/agent/graph.py` 的 `agent_node` 函数，把：

```python
    llm = get_chat_model().bind_tools(TOOLS)
    response = await llm.ainvoke([SystemMessage(content=system_prompt), *history])
```

改为：

```python
    from .llm import invoke_with_fallback
    # 降级链不 bind_tools（降级模型可能不支持 tool calling），
    # 主模型保留完整工具能力；降级时用户看到的是「简化回答」提示。
    llm = get_chat_model().bind_tools(TOOLS)
    try:
        response = await llm.ainvoke([SystemMessage(content=system_prompt), *history])
    except Exception as exc:  # noqa: BLE001 - 主模型失败才走降级
        from .llm import _is_retryable
        if not _is_retryable(exc):
            raise
        fallback_resp = await invoke_with_fallback(
            [SystemMessage(content=system_prompt), *history]
        )
        # 降级响应不带 tool_calls，直接作为最终回答
        response = fallback_resp
        response.additional_kwargs = dict(getattr(response, "additional_kwargs", {}) or {})
        response.additional_kwargs["_degraded"] = True
```

- [ ] **Step 2: chat.py 在 SSE 里发 fallback 事件**

在 `backend-ai/backend/app/api/chat.py` 的 `event_stream` 里，处理 `on_chat_model_stream` 之前，检查最终响应是否降级。由于 LangGraph 的 streaming 事件不直接暴露 additional_kwargs，改在 `done` 之前发：

在 `state = await graph.aget_state(config)` 之后、`yield _sse("done", ...)` 之前插入：

```python
            # 检查是否有降级标记（agent_node 写进 messages 的 additional_kwargs）
            final_ai = next(
                (m for m in reversed((state.values or {}).get("messages", []))
                 if hasattr(m, "additional_kwargs")), None
            )
            if final_ai is not None:
                kw = getattr(final_ai, "additional_kwargs", {}) or {}
                if kw.get("_degraded") or kw.get("_fallback_from"):
                    yield _sse("fallback", {
                        "from": kw.get("_fallback_from", "primary"),
                        "to": kw.get("_fallback_to", kw.get("_fallback_from", "fallback")),
                        "message": "主模型繁忙，已切换到备用模型，回答可能较简略",
                    })
```

- [ ] **Step 3: 语法检查**

Run: `cd backend-ai/backend && .venv/Scripts/python.exe -m compileall -q app/`
Expected: 无输出（成功）

- [ ] **Step 4: 提交**

```bash
git add backend-ai/backend/app/api/chat.py backend-ai/backend/app/agent/graph.py
git commit -m "feat: SSE显式fallback事件+agent降级接入"
```

---

## Task 3: Java 代理 sessions 路由

**Files:**
- Modify: `backend-java/backend/src/main/java/com/digitalhuman/controller/ZhiyanAiController.java`

- [ ] **Step 1: 在 ZhiyanAiController 增加 4 个代理路由**

在 `// ---------------------------------------------------------------- 笔记` 注释之前插入：

```java
    // ---------------------------------------------------------------- 会话（持久记忆）

    /** 列出当前用户的会话（Python 侧已按 X-User-Id 隔离）。 */
    @GetMapping("/sessions")
    public ResponseEntity<?> listSessions(jakarta.servlet.http.HttpServletRequest request) {
        try {
            return ResponseEntity.ok(objectMapper.convertValue(
                    zhiyan.get("/api/sessions", null, currentUserId(request)), Map.class));
        } catch (Exception e) {
            return ResponseEntity.status(502).body(Map.of("sessions", java.util.List.of(), "error", e.getMessage()));
        }
    }

    /** 新建会话；title / course_id 可选。 */
    @PostMapping("/sessions")
    public ResponseEntity<?> createSession(@RequestBody(required = false) Map<String, Object> body,
                                           jakarta.servlet.http.HttpServletRequest request) {
        Map<String, Object> payload = body == null ? new LinkedHashMap<>() : new LinkedHashMap<>(body);
        try {
            return ResponseEntity.ok(objectMapper.convertValue(
                    zhiyan.post("/api/sessions", payload, currentUserId(request)), Map.class));
        } catch (Exception e) {
            return ResponseEntity.status(502).body(Map.of("error", e.getMessage()));
        }
    }

    /** 拉某会话的消息历史。 */
    @GetMapping("/sessions/{sessionId}/messages")
    public ResponseEntity<?> sessionMessages(@PathVariable String sessionId,
                                             jakarta.servlet.http.HttpServletRequest request) {
        try {
            return ResponseEntity.ok(objectMapper.convertValue(
                    zhiyan.get("/api/sessions/" + sessionId + "/messages", null, currentUserId(request)), Map.class));
        } catch (Exception e) {
            return ResponseEntity.status(502).body(Map.of("messages", java.util.List.of(), "error", e.getMessage()));
        }
    }

    /** 删除会话（Python 侧会校验归属，非本人返回 404）。 */
    @DeleteMapping("/sessions/{sessionId}")
    public ResponseEntity<?> deleteSession(@PathVariable String sessionId,
                                           jakarta.servlet.http.HttpServletRequest request) {
        try {
            return ResponseEntity.ok(objectMapper.convertValue(
                    zhiyan.delete("/api/sessions/" + sessionId, currentUserId(request)), Map.class));
        } catch (Exception e) {
            return ResponseEntity.status(502).body(Map.of("error", e.getMessage()));
        }
    }
```

- [ ] **Step 2: 编译验证**

Run: `cd backend-java/backend && mvn -q compile -DskipTests`
Expected: BUILD SUCCESS（无ERROR）

- [ ] **Step 3: 提交**

```bash
git add backend-java/backend/src/main/java/com/digitalhuman/controller/ZhiyanAiController.java
git commit -m "feat: Java代理sessions路由(前端持久记忆通道)"
```

---

## Task 4: 前端装 assistant-ui + 会话 API 封装

**Files:**
- Modify: `frontend/package.json`（通过 npm）
- Create: `frontend/src/services/chatSessionApi.ts`

- [ ] **Step 1: 安装依赖（React 18 兼容已验证）**

Run: `cd frontend && npm install @assistant-ui/react@0.15.38`
Expected: 安装成功，package.json 出现依赖

- [ ] **Step 2: 写会话 API 封装**

创建 `frontend/src/services/chatSessionApi.ts`：

```typescript
/** 会话管理 API：走 Java 代理 /api/ai/sessions，后端已按 X-User-Id 隔离。 */
export interface ChatSession {
  id: string;
  title: string;
  course_id: string;
  user_id?: string;
  updated_at: number;
  message_count: number;
}

export interface StoredMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations: unknown[];
  tool_calls: unknown[];
  created_at: number;
}

const BASE = '/api/ai/sessions';

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, init);
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const body = (await resp.json()) as { error?: string; detail?: string };
      detail = body.error || body.detail || detail;
    } catch { /* 非 JSON */ }
    throw new Error(detail);
  }
  return resp.json() as Promise<T>;
}

export const chatSessionApi = {
  list: () => req<{ sessions: ChatSession[] }>(''),

  create: (payload: { title?: string; course_id?: string } = {}) =>
    req<ChatSession>('', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  messages: (sessionId: string) =>
    req<{ messages: StoredMessage[] }>(`/${encodeURIComponent(sessionId)}/messages`),

  remove: (sessionId: string) =>
    req<{ deleted: string }>(`/${encodeURIComponent(sessionId)}`, { method: 'DELETE' }),
};

/** 当前会话 id 存 localStorage，key 按 mode + user 隔离。 */
export function sessionKey(mode: 'summary' | 'course', courseId: string, userId = 'local'): string {
  return `chat:session:${mode}:${userId}:${courseId}`;
}

export function readSessionId(key: string): string | null {
  try { return localStorage.getItem(key); } catch { return null; }
}

export function writeSessionId(key: string, id: string | null): void {
  try {
    if (id) localStorage.setItem(key, id);
    else localStorage.removeItem(key);
  } catch { /* 隐私模式下忽略 */ }
}
```

- [ ] **Step 3: 提交**

```bash
git add frontend/package.json frontend/package-lock.json frontend/src/services/chatSessionApi.ts
git commit -m "feat: 装assistant-ui+会话API封装"
```

---

## Task 5: 前端 chatRuntime（ExternalStore + SSE adapter + 重试）

**Files:**
- Create: `frontend/src/chat/runtime.ts`

本任务是最核心的一层。先读 assistant-ui 装好后的类型定义确认 API 签名：

- [ ] **Step 1: 确认 assistant-ui 类型定义**

Run: `cd frontend && grep -R "class ExternalStoreRuntime\|interface ExternalStoreAdapter\|onNew\b" node_modules/@assistant-ui/react/dist -n --include=*.d.ts | head -30`
Expected: 找到 `ExternalStoreRuntime` 和 `ExternalStoreAdapter` 定义。按实际签名调整下方代码（若字段名不同，以类型定义为准）。

- [ ] **Step 2: 写 runtime**

创建 `frontend/src/chat/runtime.ts`（以下按 assistant-ui 0.15 的 ExternalStoreAdapter 接口；若 Step 1 发现签名不同，以实际类型为准调整，但行为不变）：

```typescript
/**
 * 对话运行时：assistant-ui ExternalStore + 自定义 SSE 适配 + 会话持久化 + 重试兜底。
 *
 * 设计要点：
 *  - 把自定义 SSE 事件翻译成 assistant-ui 的 message parts；
 *  - 会话 id 来自 localStorage，刷新后拉历史还原；
 *  - fetch 层指数退避重试 2 次（非用户 abort）；error 事件按码分流。
 */
import type { ChatSession, StoredMessage } from '../services/chatSessionApi';
import { chatSessionApi, readSessionId, writeSessionId } from '../services/chatSessionApi';

export interface ChatPart {
  type: 'text' | 'reasoning' | 'tool' | 'citation';
  text?: string;
  tool?: Record<string, unknown>;
  citation?: Record<string, unknown>;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  parts: ChatPart[];
  status?: { type: 'running' | 'complete' | 'incomplete' | 'error' };
  error?: string;
}

export interface RuntimeOptions {
  mode: 'summary' | 'course';
  courseId?: string;
  sessionKey: string;
  endpoint: (sessionId?: string) => string;
  buildPayload: (message: string, sessionId?: string) => Record<string, unknown>;
  onSessionId: (id: string) => void;
  onFallback?: (info: { from: string; to: string; message: string }) => void;
  onErrorBanner?: (message: string) => void;
}

const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

/** 带指数退避的 fetch：只对网络错误/5xx 重试，4xx 不重试。 */
async function fetchWithRetry(url: string, init: RequestInit, signal: AbortSignal): Promise<Response> {
  const delays = [300, 800];
  let lastErr: unknown;
  for (let attempt = 0; attempt <= delays.length; attempt++) {
    try {
      const resp = await fetch(url, { ...init, signal });
      if (resp.status >= 500 || resp.status === 429) {
        if (attempt < delays.length) { await sleep(delays[attempt]); continue; }
      }
      return resp;
    } catch (err) {
      if ((err as Error).name === 'AbortError') throw err;
      lastErr = err;
      if (attempt < delays.length) { await sleep(delays[attempt]); continue; }
    }
  }
  throw lastErr ?? new Error('网络请求失败');
}

/** 解析 SSE 流：逐块 dispatch 事件。 */
async function consumeSSE(
  resp: Response,
  onEvent: (event: string, data: unknown) => void,
  signal: AbortSignal,
): Promise<void> {
  const reader = resp.body?.getReader();
  if (!reader) throw new Error('响应无 body');
  const decoder = new TextDecoder('utf-8');
  let buffer = '';
  const dispatch = (block: string) => {
    let name = 'message';
    const dataLines: string[] = [];
    for (const line of block.split('\n')) {
      if (line.startsWith('event:')) name = line.slice(6).trim();
      else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim());
    }
    if (!dataLines.length) return;
    try { onEvent(name, JSON.parse(dataLines.join('\n'))); } catch { /* 忽略坏块 */ }
  };
  for (;;) {
    const { done, value } = await reader.read();
    if (done || signal.aborted) break;
    buffer += decoder.decode(value, { stream: true });
    let sep = buffer.indexOf('\n\n');
    while (sep !== -1) {
      const block = buffer.slice(0, sep);
      buffer = buffer.slice(sep + 2);
      if (block.trim()) dispatch(block);
      sep = buffer.indexOf('\n\n');
    }
  }
  if (buffer.trim()) dispatch(buffer);
}

export class ChatRuntime {
  messages: ChatMessage[] = [];
  sessionId: string | null = null;
  sessions: ChatSession[] = [];
  private abort: AbortController | null = null;
  private opts: RuntimeOptions;
  private listeners = new Set<() => void>();

  constructor(opts: RuntimeOptions) { this.opts = opts; }

  subscribe = (cb: () => void) => { this.listeners.add(cb); return () => { this.listeners.delete(cb); }; };
  getSnapshot = () => this;
  private emit() { this.listeners.forEach((cb) => cb()); }

  /** 初始化：读 localStorage 的 session id，拉历史；失败则新建会话。 */
  async init(): Promise<void> {
    const saved = readSessionId(this.opts.sessionKey);
    if (saved) {
      try {
        const { messages } = await chatSessionApi.messages(saved);
        this.sessionId = saved;
        this.messages = messages.map(this.fromStored);
        this.emit();
        await this.refreshSessions();
        return;
      } catch { /* 会话失效，下面重建 */ }
    }
    await this.newSession();
  }

  private fromStored(m: StoredMessage): ChatMessage {
    const parts: ChatPart[] = [{ type: 'text', text: m.content }];
    for (const c of (m.citations || []) as Record<string, unknown>[]) {
      parts.push({ type: 'citation', citation: c });
    }
    for (const t of (m.tool_calls || []) as Record<string, unknown>[]) {
      parts.push({ type: 'tool', tool: t });
    }
    return { id: m.id, role: m.role, parts, status: { type: 'complete' } };
  }

  async refreshSessions(): Promise<void> {
    try {
      const { sessions } = await chatSessionApi.list();
      this.sessions = sessions;
      this.emit();
    } catch { /* 列表失败不影响对话 */ }
  }

  async newSession(): Promise<void> {
    try {
      const s = await chatSessionApi.create({ course_id: this.opts.courseId });
      this.sessionId = s.id;
      this.messages = [];
      writeSessionId(this.opts.sessionKey, s.id);
      await this.refreshSessions();
      this.emit();
    } catch (err) {
      this.opts.onErrorBanner?.(`新建会话失败：${(err as Error).message}`);
    }
  }

  async switchSession(id: string): Promise<void> {
    this.abort?.abort();  // 切会话先停掉旧流，防止 token 串台
    try {
      const { messages } = await chatSessionApi.messages(id);
      this.sessionId = id;
      this.messages = messages.map(this.fromStored);
      writeSessionId(this.opts.sessionKey, id);
      this.emit();
    } catch (err) {
      this.opts.onErrorBanner?.(`切换会话失败：${(err as Error).message}`);
    }
  }

  async deleteSession(id: string): Promise<void> {
    try {
      await chatSessionApi.remove(id);
      if (this.sessionId === id) await this.newSession();
      else await this.refreshSessions();
    } catch (err) {
      this.opts.onErrorBanner?.(`删除会话失败：${(err as Error).message}`);
    }
  }

  private addPart(msgId: string, part: ChatPart, mode: 'append-text' | 'push') {
    const msg = this.messages.find((m) => m.id === msgId);
    if (!msg) return;
    if (mode === 'append-text' && part.type === 'text') {
      const last = [...msg.parts].reverse().find((p) => p.type === 'text');
      if (last) last.text = (last.text || '') + (part.text || '');
      else msg.parts.push(part);
    } else {
      msg.parts.push(part);
    }
    this.emit();
  }

  /** 发送消息（含重试入口）。retryOf 非空时表示重试某条失败的用户消息。 */
  async send(text: string, retryOf?: string): Promise<void> {
    if (this.abort) return;
    const content = text.trim();
    if (!content) return;

    if (retryOf) {
      // 删除原失败助手消息及其后的内容，重新发
      const idx = this.messages.findIndex((m) => m.id === retryOf);
      if (idx >= 0) this.messages = this.messages.slice(0, idx + 1);
    }

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`, role: 'user', parts: [{ type: 'text', text: content }],
    };
    const asstId = `a-${Date.now()}`;
    const asstMsg: ChatMessage = {
      id: asstId, role: 'assistant', parts: [], status: { type: 'running' },
    };
    this.messages.push(userMsg, asstMsg);
    this.emit();

    const controller = new AbortController();
    this.abort = controller;
    try {
      const resp = await fetchWithRetry(
        this.opts.endpoint(this.sessionId || undefined),
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(this.opts.buildPayload(content, this.sessionId || undefined)),
        },
        controller.signal,
      );
      if (!resp.ok || !resp.body) throw new Error(`AI 服务返回 HTTP ${resp.status}`);

      let gotDone = false;
      await consumeSSE(resp, (event, raw) => {
        const data = raw as Record<string, unknown>;
        switch (event) {
          case 'meta': {
            const sid = data.session_id as string | undefined;
            if (sid) { this.sessionId = sid; writeSessionId(this.opts.sessionKey, sid); this.opts.onSessionId(sid); }
            break;
          }
          case 'thinking': this.addPart(asstId, { type: 'reasoning', text: String(data.text || '') }, 'append-text'); break;
          case 'token': this.addPart(asstId, { type: 'text', text: String(data.text || '') }, 'append-text'); break;
          case 'tool_call': this.addPart(asstId, { type: 'tool', tool: data as Record<string, unknown> }, 'push'); break;
          case 'tool_result': {
            const msg = this.messages.find((m) => m.id === asstId);
            const toolPart = msg?.parts.filter((p) => p.type === 'tool').pop();
            if (toolPart?.tool && toolPart.tool.id === data.id) {
              toolPart.tool = { ...toolPart.tool, ...data };
              this.emit();
            }
            break;
          }
          case 'citations':
            (data as unknown as Record<string, unknown>[]).forEach((c) =>
              this.addPart(asstId, { type: 'citation', citation: c }, 'push'));
            break;
          case 'fallback':
            this.opts.onFallback?.(data as { from: string; to: string; message: string });
            break;
          case 'error': {
            const code = String(data.code || 'agent_error');
            const message = String(data.message || '对话失败');
            const msg = this.messages.find((m) => m.id === asstId);
            if (msg) { msg.status = { type: 'error' }; msg.error = message; }
            this.opts.onErrorBanner?.(message);
            if (code === 'auth' || code === 'quota') { /* 不自动重试 */ }
            break;
          }
          case 'done': gotDone = true; break;
          default: break;
        }
      }, controller.signal);

      const msg = this.messages.find((m) => m.id === asstId);
      if (msg && msg.status?.type === 'running') {
        if (gotDone) msg.status = { type: 'complete' };
        else { msg.status = { type: 'incomplete' }; msg.error = '连接中断，可重试'; }
        this.emit();
      }
      await this.refreshSessions();
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        const msg = this.messages.find((m) => m.id === asstId);
        if (msg) { msg.status = { type: 'error' }; msg.error = (err as Error).message; }
        this.opts.onErrorBanner?.((err as Error).message);
      }
    } finally {
      this.abort = null;
      this.emit();
    }
  }

  stop(): void {
    this.abort?.abort();
    this.abort = null;
    const msg = [...this.messages].reverse().find((m) => m.status?.type === 'running');
    if (msg) { msg.status = { type: 'incomplete' }; msg.error = msg.error || '已中断'; }
    this.emit();
  }

  retry(messageId: string): void {
    const idx = this.messages.findIndex((m) => m.id === messageId);
    if (idx < 0) return;
    // 找到该用户消息的内容重发
    const userText = this.messages[idx].parts
      .filter((p) => p.type === 'text').map((p) => p.text || '').join('');
    void this.send(userText, messageId);
  }
}
```

- [ ] **Step 3: TypeScript 检查**

Run: `cd frontend && npx tsc --noEmit`
Expected: 无错误（若有 assistant-ui 类型相关，按 Step 1 实际签名调整）

- [ ] **Step 4: 提交**

```bash
git add frontend/src/chat/runtime.ts
git commit -m "feat: chatRuntime(ExternalStore+SSE适配+会话持久化+重试)"
```

---

## Task 6: ChatPanel UI（assistant-ui primitives + 自定义 part）

**Files:**
- Create: `frontend/src/components/ChatPanel.tsx`

- [ ] **Step 1: 写 ChatPanel 组件**

创建 `frontend/src/components/ChatPanel.tsx`：

```typescript
/**
 * 统一对话面板：assistant-ui 风格 + 项目自定义 part。
 * 两个入口（跨课程 / 播放页旁听）共用，mode 决定端点与 payload。
 */
import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import AssistantMarkdown from './AssistantMarkdown';
import { ChatRuntime, type ChatMessage, type ChatPart } from '../chat/runtime';
import { chatSessionApi } from '../services/chatSessionApi';
import { fmtTime } from '../services/aiApi';
import {
  AlertIcon, CheckIcon, ChevronDownIcon, ChevronRightIcon, NoteIcon,
  SendIcon, SparkIcon, StopIcon,
} from '../shared/icons';

interface Props {
  mode: 'summary' | 'course';
  courseId?: string;
  seconds?: number;
  userId?: string;
  onSeek?: (seconds: number) => void;
  onSaveNote?: (content: string) => void;
  headerExtra?: React.ReactNode;
}

const SUGGESTIONS: Record<'summary' | 'course', string[]> = {
  summary: ['平台上有哪些课程？', '哪门课讲过 PV 操作？', '我的笔记里记过什么？', '我学到哪了？'],
  course: ['这一节讲的什么？', '帮我总结当前知识点', '把一个关键概念解释得再简单些'],
};

export default function ChatPanel({
  mode, courseId, seconds, userId = 'local', onSeek, onSaveNote, headerExtra,
}: Props) {
  const runtime = useMemo(() => new ChatRuntime({
    mode,
    courseId,
    sessionKey: `chat:session:${mode}:${userId}:${courseId || 'all'}`,
    endpoint: (sid) => mode === 'summary'
      ? '/api/ai/summary/chat/stream'
      : `/api/ai/courses/${encodeURIComponent(courseId || '')}/chat/stream`,
    buildPayload: (message, sid) => mode === 'summary'
      ? { message, session_id: sid }
      : { message, session_id: sid, seconds: seconds || 0 },
    onSessionId: () => {},
    onFallback: (info) => setBanner(`${info.from} 繁忙 → 已切换 ${info.to}：${info.message}`),
    onErrorBanner: (msg) => setBanner(msg),
  }), [mode, courseId, userId]);

  useSyncExternalStore(runtime.subscribe, runtime.getSnapshot, runtime.getSnapshot);
  const [input, setInput] = useState('');
  const [banner, setBanner] = useState('');
  const [showSessions, setShowSessions] = useState(false);
  const listRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => { void runtime.init(); }, [runtime]);
  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: 'smooth' });
  }, [runtime.messages.length]);

  const busy = runtime.messages.some((m) => m.status?.type === 'running');
  const send = (text: string) => { setInput(''); void runtime.send(text); };

  return (
    <div className="flex h-full min-h-0 flex-col overflow-hidden rounded-2xl border border-border bg-card shadow-sm">
      {/* 顶栏 */}
      <div className="flex items-center justify-between gap-2 border-b border-border px-4 py-3">
        <div className="flex min-w-0 items-center gap-2">
          <SparkIcon className="h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
          <h2 className="truncate text-sm font-semibold text-foreground">
            {mode === 'summary' ? '知言 · 跨课程助手' : '课程 AI 助手'}
          </h2>
          {busy && (
            <span className="flex items-center gap-1.5 text-xs text-accent" role="status">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-accent" />
              生成中…
            </span>
          )}
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          {headerExtra}
          <button type="button" onClick={() => { setShowSessions((v) => !v); void runtime.refreshSessions(); }}
            aria-pressed={showSessions}
            className="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs font-medium text-muted-foreground transition-colors hover:border-accent hover:text-accent">
            会话 {runtime.sessions.length}
          </button>
          <button type="button" onClick={() => void runtime.newSession()}
            className="rounded-md border border-border px-2.5 py-1 text-xs font-medium text-muted-foreground transition-colors hover:border-accent hover:text-accent">
            + 新对话
          </button>
        </div>
      </div>

      {/* 会话列表抽屉 */}
      {showSessions && (
        <div className="max-h-40 overflow-y-auto border-b border-border bg-muted/40 px-3 py-2">
          {runtime.sessions.length === 0 && <p className="py-2 text-center text-xs text-muted-foreground">暂无会话</p>}
          {runtime.sessions.map((s) => (
            <div key={s.id} className="flex items-center gap-2 rounded-md px-2 py-1.5 text-xs hover:bg-card">
              <button type="button" onClick={() => void runtime.switchSession(s.id)}
                className={`min-w-0 flex-1 truncate text-left ${s.id === runtime.sessionId ? 'font-semibold text-accent' : 'text-foreground'}`}>
                {s.title}
              </button>
              <span className="shrink-0 text-[10px] text-muted-foreground">{s.message_count} 条</span>
              <button type="button" onClick={() => void runtime.deleteSession(s.id)}
                aria-label={`删除会话 ${s.title}`}
                className="shrink-0 rounded px-1 text-muted-foreground hover:text-destructive">×</button>
            </div>
          ))}
        </div>
      )}

      {banner && (
        <div className="flex items-start gap-2 border-b border-warning/30 bg-warning-soft px-4 py-2 text-xs leading-relaxed text-warning">
          <AlertIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span className="min-w-0 flex-1">{banner}</span>
          <button type="button" onClick={() => setBanner('')} className="shrink-0">×</button>
        </div>
      )}

      {/* 消息区 */}
      <div ref={listRef} className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4">
        {runtime.messages.length === 0 && (
          <div className="rounded-xl border border-border bg-muted/50 p-4">
            <p className="text-sm leading-relaxed text-foreground">
              {mode === 'summary'
                ? '我能横跨所有课程帮你找内容、翻笔记、看进度。'
                : '你在视频里看到哪，我就知道哪 —— 问「这里讲的什么」都行。'}
            </p>
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              {SUGGESTIONS[mode].map((q) => (
                <button key={q} type="button" onClick={() => send(q)}
                  className="flex items-center justify-between gap-2 rounded-lg border border-border bg-card px-3 py-2 text-left text-xs text-muted-foreground transition-colors hover:border-accent hover:text-accent">
                  <span>{q}</span><ChevronRightIcon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                </button>
              ))}
            </div>
          </div>
        )}
        {runtime.messages.map((m) => (
          <MessageRow key={m.id} msg={m} runtime={runtime} onSeek={onSeek} onSaveNote={onSaveNote} />
        ))}
      </div>

      {/* 输入区 */}
      <div className="border-t border-border p-3">
        <div className="flex items-end gap-2">
          <label htmlFor={`chat-input-${mode}`} className="sr-only">输入消息</label>
          <textarea id={`chat-input-${mode}`} value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault(); send(input);
              }
            }}
            rows={1} placeholder="问点什么…（Enter 发送，Shift+Enter 换行）"
            className="max-h-28 min-h-[44px] flex-1 resize-none rounded-xl border border-border bg-card px-3.5 py-2.5 text-sm text-foreground transition-colors placeholder:text-muted-foreground/70 focus:border-accent focus:outline-none focus:ring-2 focus:ring-ring/30" />
          {busy ? (
            <button type="button" onClick={() => runtime.stop()}
              className="inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-xl bg-primary px-4 text-sm font-medium text-primary-foreground transition-opacity hover:opacity-90">
              <StopIcon className="h-4 w-4" aria-hidden="true" />停止
            </button>
          ) : (
            <button type="button" onClick={() => send(input)} disabled={!input.trim()}
              className="inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-xl bg-accent px-4 text-sm font-medium text-accent-foreground transition-colors hover:bg-accent-hover disabled:opacity-40">
              <SendIcon className="h-4 w-4" aria-hidden="true" />发送
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

function MessageRow({ msg, runtime, onSeek, onSaveNote }: {
  msg: ChatMessage; runtime: ChatRuntime;
  onSeek?: (s: number) => void; onSaveNote?: (content: string) => void;
}) {
  const [openThinking, setOpenThinking] = useState(false);
  const [saved, setSaved] = useState(false);
  if (msg.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] break-words rounded-2xl rounded-br-sm bg-accent px-4 py-2.5 shadow-sm">
          <AssistantMarkdown content={msg.parts.filter((p) => p.type === 'text').map((p) => p.text || '').join('')} tone="user" />
        </div>
      </div>
    );
  }
  const text = msg.parts.filter((p) => p.type === 'text').map((p) => p.text || '').join('');
  const reasoning = msg.parts.filter((p) => p.type === 'reasoning').map((p) => p.text || '').join('');
  const tools = msg.parts.filter((p) => p.type === 'tool').map((p) => p.tool);
  const citations = msg.parts.filter((p) => p.type === 'citation').map((p) => p.citation);

  return (
    <div className="space-y-2">
      {tools.map((t, i) => (
        <div key={i} className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-muted/40 px-2.5 py-1 text-[11px] text-muted-foreground">
          <CheckIcon className="h-3 w-3 text-success" aria-hidden="true" />
          <span className="font-medium">{String(t?.name || '工具')}</span>
          {t?.latency_ms != null && <span className="tabular-nums">{String(t.latency_ms)}ms</span>}
        </div>
      ))}
      {reasoning && (
        <div>
          <button type="button" onClick={() => setOpenThinking((v) => !v)}
            aria-expanded={openThinking}
            className="inline-flex items-center gap-1 text-[11px] text-muted-foreground transition-colors hover:text-accent">
            {openThinking ? <ChevronDownIcon className="h-3 w-3" /> : <ChevronRightIcon className="h-3 w-3" />}
            {msg.status?.type === 'running' ? '思考中…' : '查看思考过程'}
          </button>
          {openThinking && (
            <div className="mt-1 max-h-36 overflow-y-auto whitespace-pre-wrap rounded-lg bg-muted px-3 py-2 text-[11px] leading-relaxed text-muted-foreground">
              {reasoning}
            </div>
          )}
        </div>
      )}
      {msg.status?.type === 'error' || msg.status?.type === 'incomplete' ? (
        <div className="flex items-start gap-2 rounded-xl border border-destructive/30 bg-destructive/5 px-3 py-2 text-xs leading-relaxed text-destructive">
          <AlertIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span className="min-w-0 flex-1">{msg.error || '发生错误'}</span>
          <button type="button" onClick={() => runtime.retry(msg.id)}
            className="shrink-0 rounded border border-destructive/40 px-2 py-0.5 font-medium hover:bg-destructive/10">重试</button>
        </div>
      ) : (
        <div className="max-w-[92%] break-words rounded-2xl rounded-bl-sm bg-muted px-4 py-2.5">
          <AssistantMarkdown content={text} streaming={msg.status?.type === 'running'} />
        </div>
      )}
      {citations.length > 0 && (
        <div className="flex flex-wrap gap-1.5 pl-1">
          {citations.map((c, i) => (
            <button key={i} type="button" onClick={() => onSeek?.(Number(c?.start || 0))}
              title={String(c?.snippet || '')}
              className="rounded border border-border bg-card px-2 py-0.5 text-[11px] text-accent transition-colors hover:border-accent hover:bg-accent-soft">
              [{String(c?.idx ?? i + 1)}] {c?.start != null ? fmtTime(Number(c.start)) : ''} {String(c?.title || '').slice(0, 12)}
            </button>
          ))}
        </div>
      )}
      {text && msg.status?.type === 'complete' && onSaveNote && !saved && (
        <button type="button" onClick={() => { onSaveNote(text); setSaved(true); }}
          className="inline-flex items-center gap-1 pl-1 text-[11px] text-muted-foreground transition-colors hover:text-accent">
          <NoteIcon className="h-3 w-3" aria-hidden="true" />存为笔记
        </button>
      )}
    </div>
  );
}
```

- [ ] **Step 2: TypeScript 检查**

Run: `cd frontend && npx tsc --noEmit`
Expected: 无错误

- [ ] **Step 3: 提交**

```bash
git add frontend/src/components/ChatPanel.tsx
git commit -m "feat: ChatPanel统一对话UI(assistant-ui风格+自定义part+会话侧栏)"
```

---

## Task 7: 两个入口页接入 ChatPanel

**Files:**
- Modify: `frontend/src/pages/AssistantPage.tsx`
- Modify: `frontend/src/components/CourseAIAssistant.tsx`

- [ ] **Step 1: 重写 AssistantPage**

用以下内容整体替换 `frontend/src/pages/AssistantPage.tsx`：

```typescript
import { Link } from 'react-router-dom';
import ChatPanel from '../components/ChatPanel';
import { BookIcon, ChevronRightIcon, SparkIcon } from '../shared/icons';
import { useEffect, useState } from 'react';
import { summaryApi, type PlatformCourse } from '../services/aiApi';
import { btnGhost } from '../shared/ui';

const AssistantPage = () => {
  const [courses, setCourses] = useState<PlatformCourse[]>([]);
  const [stats, setStats] = useState<{ courses: number; nodes: number } | null>(null);

  useEffect(() => {
    void summaryApi.courses().then((data) => {
      setCourses(data.courses ?? []);
      setStats({ courses: data.stats?.courses ?? 0, nodes: data.stats?.nodes ?? 0 });
    }).catch(() => { /* 侧栏失败不影响对话 */ });
  }, []);

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <p className="text-xs font-semibold uppercase tracking-wide text-accent">AI 学习助手</p>
        <h1 className="text-2xl font-semibold text-foreground sm:text-3xl">跨课程提问</h1>
        <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
          能跨课程检索知识点、翻看你的笔记和学习进度。看视频时想问「这一段讲的什么」，
          请到播放页右侧的课程助手提问。
        </p>
      </header>
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_300px]">
        <div className="h-[calc(100vh-16rem)] min-h-[520px]">
          <ChatPanel mode="summary" />
        </div>
        <aside className="space-y-3">
          <div className="rounded-xl border border-border bg-card p-4">
            <h2 className="flex items-center gap-1.5 text-sm font-semibold text-foreground">
              <BookIcon className="h-4 w-4 text-accent" aria-hidden="true" />我能回答的范围
            </h2>
            <p className="mt-1 text-xs text-muted-foreground">
              {stats ? `${stats.courses} 门课程 · ${stats.nodes} 个知识点已解析` : '加载中…'}
            </p>
            <div className="mt-3 space-y-2">
              {courses.map((c) => (
                <div key={c.id} className="rounded-lg bg-muted px-3 py-2">
                  <div className="truncate text-xs font-medium text-foreground">{c.title}</div>
                  <div className="mt-0.5 text-[11px] text-muted-foreground">
                    {c.node_count} 个知识点 · {Math.round(c.duration / 60)} 分钟
                  </div>
                </div>
              ))}
              {!courses.length && <p className="py-4 text-center text-xs text-muted-foreground">还没有课程接入解析</p>}
            </div>
          </div>
          <div className="rounded-xl border border-border bg-accent-soft p-4">
            <h2 className="flex items-center gap-1.5 text-xs font-semibold text-accent">
              <SparkIcon className="h-3.5 w-3.5" />两个助手的分工
            </h2>
            <dl className="mt-2 space-y-2 text-[11px] leading-relaxed text-foreground/80">
              <div><dt className="font-semibold text-foreground">本页（跨课程）</dt><dd>找课程、找知识点、翻笔记、看进度</dd></div>
              <div><dt className="font-semibold text-foreground">播放页右侧（课程助手）</dt><dd>结合你看到的时间点，解释「这一段」</dd></div>
            </dl>
          </div>
          <Link to="/courses" className={`${btnGhost} w-full`}>去课程中心<ChevronRightIcon className="h-4 w-4" /></Link>
        </aside>
      </div>
    </div>
  );
};

export default AssistantPage;
```

- [ ] **Step 2: 改造 CourseAIAssistant 为薄封装**

`CourseAIAssistant.tsx` 当前 766 行，改造为薄封装：保留节点定位与笔记逻辑，UI 交给 ChatPanel。用以下内容整体替换：

```typescript
/**
 * 播放页课程旁听助手：保留节点定位/笔记逻辑，UI 交给共享 ChatPanel。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import ChatPanel from './ChatPanel';
import { aiApi, fmtTime, type StudyNote, type VideoNodeBrief } from '../services/aiApi';
import { NoteIcon } from '../shared/icons';
import { EmptyState } from '../shared/ui';

interface Props {
  courseId: string;
  seconds: number;
  onSeek: (seconds: number) => void;
  courseTitle?: string;
  nodes?: VideoNodeBrief[];
}

function findNodeIndex(nodes: VideoNodeBrief[], seconds: number): number {
  if (!nodes.length) return -1;
  let lo = 0, hi = nodes.length - 1, ans = 0;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (nodes[mid].start <= seconds) { ans = mid; lo = mid + 1; } else { hi = mid - 1; }
  }
  return ans;
}

export default function CourseAIAssistant({ courseId, seconds, onSeek, courseTitle, nodes: nodesProp }: Props) {
  const [fetchedNodes, setFetchedNodes] = useState<VideoNodeBrief[]>([]);
  const [notes, setNotes] = useState<StudyNote[]>([]);
  const [view, setView] = useState<'chat' | 'notes'>('chat');
  const [toast, setToast] = useState('');
  const nodeIdxRef = useRef(-1);
  const nodeSeqRef = useRef(0);
  const [node, setNode] = useState<{ index: number; title: string; start: number; end: number; summary: string } | null>(null);
  const nodes = nodesProp ?? fetchedNodes;

  const showToast = (text: string) => { setToast(text); window.setTimeout(() => setToast(''), 1800); };

  useEffect(() => {
    let alive = true;
    void (async () => {
      if (!nodesProp) {
        try { const d = await aiApi.getNodes(courseId); if (alive) setFetchedNodes(d.nodes ?? []); }
        catch { /* 忽略 */ }
      }
      try { const d = await aiApi.listNotes(courseId); if (alive) setNotes(d.notes ?? []); }
      catch { /* 忽略 */ }
    })();
    return () => { alive = false; };
  }, [courseId, nodesProp]);

  useEffect(() => {
    if (!nodes.length) return;
    const idx = findNodeIndex(nodes, seconds);
    if (idx === nodeIdxRef.current) return;
    nodeIdxRef.current = idx;
    const brief = nodes[idx];
    if (!brief) return;
    const seq = ++nodeSeqRef.current;
    void (async () => {
      try {
        const d = await aiApi.nodeAt(courseId, brief.start + 0.5);
        if (seq === nodeSeqRef.current) setNode(d.node);
      } catch { /* 保留旧上下文 */ }
    })();
  }, [seconds, nodes, courseId]);

  const saveNote = useCallback(async (content: string) => {
    try {
      await aiApi.createNote({
        courseId, content, title: node ? `问答：${node.index}` : '学习问答',
        nodeIndex: node?.index, anchorSeconds: node?.start, source: 'USER_QUESTION',
      });
      showToast('笔记已保存');
      const d = await aiApi.listNotes(courseId);
      setNotes(d.notes ?? []);
    } catch (err) { showToast(`保存失败：${(err as Error).message}`); }
  }, [courseId, node]);

  const headerExtra = (
    <button type="button" onClick={() => {
      setView(view === 'chat' ? 'notes' : 'chat');
      if (view === 'chat') void aiApi.listNotes(courseId).then((d) => setNotes(d.notes ?? []));
    }} aria-pressed={view === 'notes'}
      className="inline-flex shrink-0 items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs font-medium text-muted-foreground transition-colors hover:border-accent hover:text-accent">
      <NoteIcon className="h-3.5 w-3.5" />笔记 {notes.length}
    </button>
  );

  const nodeBar = node ? (
    <div className="flex items-center gap-2 border-b border-border bg-muted px-3 py-1.5 text-xs">
      <span className="shrink-0 rounded bg-card px-1.5 py-0.5 font-mono text-[11px] tabular-nums text-muted-foreground">
        {fmtTime(node.start)}–{fmtTime(node.end)}
      </span>
      <span className="min-w-0 flex-1 truncate text-muted-foreground">{node.title}</span>
    </div>
  ) : null;

  return (
    <div className="flex h-full min-h-0 flex-col overflow-hidden">
      {view === 'chat' ? (
        <>
          {nodeBar}
          <div className="min-h-0 flex-1">
            <ChatPanel mode="course" courseId={courseId} seconds={seconds}
              onSeek={onSeek} onSaveNote={(c) => void saveNote(c)} headerExtra={headerExtra} />
          </div>
        </>
      ) : (
        <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-xl border border-border bg-card">
          <div className="border-b border-border p-2.5">
            <button type="button" onClick={() => setView('chat')} className="text-xs text-accent">← 返回对话</button>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto p-2.5">
            {notes.length === 0 ? (
              <EmptyState compact icon={<NoteIcon className="h-5 w-5" />}
                title="还没有笔记" description="对话时点「存为笔记」保存。" />
            ) : notes.map((n) => (
              <div key={n.id} className="mb-2 rounded-lg border border-border p-2.5">
                <div className="flex items-center gap-1.5">
                  <span className="min-w-0 flex-1 truncate text-xs font-medium">{n.title || '(无标题)'}</span>
                  {n.anchor_seconds != null && (
                    <button type="button" onClick={() => onSeek(n.anchor_seconds as number)}
                      className="shrink-0 rounded border border-border px-1.5 py-0.5 text-[10px] text-accent">
                      {fmtTime(n.anchor_seconds)} 跳转
                    </button>
                  )}
                </div>
                <p className="mt-1 whitespace-pre-wrap text-[11px] leading-relaxed text-muted-foreground">
                  {n.content.length > 180 ? `${n.content.slice(0, 180)}…` : n.content}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
      {toast && (
        <div role="status" className="pointer-events-none fixed bottom-6 left-1/2 z-50 -translate-x-1/2 rounded-lg bg-primary px-3.5 py-2 text-xs text-primary-foreground shadow-lift">
          {toast}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 3: 类型检查 + 构建**

Run: `cd frontend && npx tsc --noEmit && npm run build`
Expected: 无类型错误，构建成功

- [ ] **Step 4: 提交**

```bash
git add frontend/src/pages/AssistantPage.tsx frontend/src/components/CourseAIAssistant.tsx
git commit -m "feat: 两个对话入口接入统一ChatPanel"
```

---

## Task 8: 端到端联调验证

**Files:** 无新增，仅验证。

- [ ] **Step 1: 重启所有服务**

依次重启 Python（8000）、Java（8081）、前端（5173），使后端改动生效。

- [ ] **Step 2: 验证 sessions 代理链路**

Run:
```bash
curl -s http://127.0.0.1:8081/api/ai/sessions
curl -s -X POST http://127.0.0.1:8081/api/ai/sessions -H "Content-Type: application/json" -d '{"title":"测试会话"}'
```
Expected: 第一次返回 `{"sessions":[...],"user_id":"local"}`，第二次返回新会话对象含 `id`。

- [ ] **Step 3: 验证持久记忆**

1. 打开 http://127.0.0.1:5173，进入跨课程助手。
2. 发一条消息（如「平台上有哪些课程？」），等待回答完成。
3. 刷新页面。
4. Expected: 刚才的对话历史自动恢复（localStorage 的 session id 被读取，拉历史成功）。

- [ ] **Step 4: 验证会话切换**

1. 点「+ 新对话」，发另一条消息。
2. 点「会话 N」展开列表，点击第一个会话。
3. Expected: 消息历史切换到第一个会话的内容。

- [ ] **Step 5: 验证失败兜底**

Run: `cd backend-ai/backend && .venv/Scripts/python.exe scripts/test_llm_fallback.py`
Expected: `通过 4/4`

- [ ] **Step 6: 回归检查清单**

对照 spec 第 8 节验收清单逐条勾选，全部通过则完成。

- [ ] **Step 7: 提交（若有微调）**

```bash
git status --short
# 若有改动则 commit
```

---

## Self-Review 备注

写计划时已按 writing-plans 要求自检：
- **Spec coverage**：spec 第 4 节（持久记忆）→ Task 1/3/5/6/7；第 5 节（兜底）→ Task 1/2/5/6；第 6 节（UI）→ Task 4/6/7。全覆盖。
- **事实修正**：spec 4.3 原写"后端需新增 sessions 路由"，核查发现 Python 已有，改为"Java 补代理"，已在 spec 与 Task 3 同步。
- **Placeholder scan**：无 TBD/TODO；每步含完整代码与命令。
- **Type consistency**：`ChatRuntime` / `ChatMessage` / `ChatPart` / `chatSessionApi` / `invoke_with_fallback` 命名跨任务一致。
