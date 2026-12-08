/**
 * 对话运行时：自定义 SSE 适配 + 会话持久化 + 重试兜底。
 *
 * 设计要点：
 *  - 把自定义 SSE 事件翻译成消息 parts（text/reasoning/tool/citation）；
 *  - 会话 id 来自 localStorage，刷新后拉历史还原；
 *  - fetch 层指数退避重试 2 次（非用户 abort）；error 事件按码分流；
 *  - 用 versioned snapshot 让 useSyncExternalStore 能感知就地变更
 *    （返回同一对象引用时 React 不会重渲染，这是必须的）；
 *  - 用 generation 计数守卫「切换会话 / 新建会话」与在途 send 的竞态，
 *    避免旧请求的 token / 状态写进新会话。
 */
import type { ChatSession, StoredMessage } from '../services/chatSessionApi';
import { chatSessionApi, readSessionId, writeSessionId } from '../services/chatSessionApi';
import type { QuizPayload } from '../services/quizApi';

export interface ChatPart {
  type: 'text' | 'reasoning' | 'tool' | 'citation' | 'quiz';
  text?: string;
  tool?: Record<string, unknown>;
  citation?: Record<string, unknown>;
  /** 练习题数据（后端 quiz 事件） */
  quiz?: QuizPayload;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  parts: ChatPart[];
  status?: { type: 'running' | 'complete' | 'incomplete' | 'error' };
  error?: string;
}

/** 供 useSyncExternalStore 使用的不可变快照（每次 emit 换新对象）。 */
export interface ChatSnapshot {
  messages: ChatMessage[];
  sessions: ChatSession[];
  sessionId: string | null;
  version: number;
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
  /**
   * 可选：part 级就地变更（追加 token）时的额外通知。
   * 快照已通过 version 变化触发重渲染，这个回调只在需要额外副作用时用。
   */
  onPartsChange?: () => void;
}

/** 可中断的等待：abort 时立刻 reject，避免退避期间阻塞切换会话。 */
function sleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise<void>((resolve, reject) => {
    if (signal?.aborted) {
      reject(new DOMException('Aborted', 'AbortError'));
      return;
    }
    const onAbort = () => {
      clearTimeout(timer);
      reject(new DOMException('Aborted', 'AbortError'));
    };
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', onAbort);
      resolve();
    }, ms);
    signal?.addEventListener('abort', onAbort, { once: true });
  });
}

/** 带指数退避的 fetch：只对网络错误/5xx/429 重试，4xx 不重试。 */
async function fetchWithRetry(
  url: string,
  init: RequestInit,
  signal: AbortSignal,
): Promise<Response> {
  const delays = [300, 800];
  let lastErr: unknown;
  for (let attempt = 0; attempt <= delays.length; attempt++) {
    try {
      const resp = await fetch(url, { ...init, signal });
      if (resp.status >= 500 || resp.status === 429) {
        if (attempt < delays.length) {
          await sleep(delays[attempt], signal);
          continue;
        }
      }
      return resp;
    } catch (err) {
      if ((err as Error).name === 'AbortError') throw err;
      lastErr = err;
      if (attempt < delays.length) {
        await sleep(delays[attempt], signal);
        continue;
      }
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
    try {
      onEvent(name, JSON.parse(dataLines.join('\n')));
    } catch {
      /* 忽略坏块，不中断整条流 */
    }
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

  /** 会话代次：切换/新建会话时自增，用于作废在途请求。 */
  private generation = 0;

  /** 不可变快照：React 靠它判断是否需要重渲染。 */
  private snapshot: ChatSnapshot = {
    messages: [],
    sessions: [],
    sessionId: null,
    version: 0,
  };

  constructor(opts: RuntimeOptions) {
    this.opts = opts;
  }

  subscribe = (cb: () => void) => {
    this.listeners.add(cb);
    return () => {
      this.listeners.delete(cb);
    };
  };

  getSnapshot = (): ChatSnapshot => this.snapshot;

  private emit(): void {
    this.snapshot = {
      messages: this.messages,
      sessions: this.sessions,
      sessionId: this.sessionId,
      version: this.snapshot.version + 1,
    };
    this.listeners.forEach((cb) => cb());
    this.opts.onPartsChange?.();
  }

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
      } catch {
        /* 会话失效（被删/库重置），落到下面重建 */
      }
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
    } catch {
      /* 列表失败不影响对话主流程 */
    }
  }

  async newSession(): Promise<void> {
    this.abort?.abort();
    this.abort = null;
    const gen = ++this.generation;
    try {
      const s = await chatSessionApi.create({ course_id: this.opts.courseId });
      if (gen !== this.generation) return;
      this.sessionId = s.id;
      this.messages = [];
      writeSessionId(this.opts.sessionKey, s.id);
      await this.refreshSessions();
    } catch (err) {
      if (gen === this.generation) {
        this.opts.onErrorBanner?.(newSessionErrorMsg(err));
      }
    }
  }

  async switchSession(id: string): Promise<void> {
    this.abort?.abort(); // 切会话先停掉旧流，防止 token 串台
    this.abort = null;
    const gen = ++this.generation;
    try {
      const { messages } = await chatSessionApi.messages(id);
      if (gen !== this.generation) return; // 已被更新的切换取代
      this.sessionId = id;
      this.messages = messages.map(this.fromStored);
      writeSessionId(this.opts.sessionKey, id);
      this.emit();
    } catch (err) {
      if (gen === this.generation) {
        this.opts.onErrorBanner?.(switchSessionErrorMsg(err));
      }
    }
  }

  async deleteSession(id: string): Promise<void> {
    try {
      await chatSessionApi.remove(id);
      if (this.sessionId === id) await this.newSession();
      else await this.refreshSessions();
    } catch (err) {
      this.opts.onErrorBanner?.(deleteSessionErrorMsg(err));
    }
  }

  private addPart(msgId: string, part: ChatPart, mode: 'append-text' | 'push'): void {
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

  /** 发送消息。retryOf 必须是「用户消息」的 id，表示重发该条。 */
  async send(text: string, retryOf?: string): Promise<void> {
    if (this.abort) return;
    const content = text.trim();
    if (!content) return;

    if (retryOf) {
      const idx = this.messages.findIndex((m) => m.id === retryOf);
      // 只有确认是用户消息才裁剪，防止误传助手消息把提问内容截断错位
      if (idx >= 0 && this.messages[idx].role === 'user') {
        this.messages = this.messages.slice(0, idx + 1);
      }
    }

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: 'user',
      parts: [{ type: 'text', text: content }],
    };
    const asstId = `a-${Date.now()}`;
    const asstMsg: ChatMessage = {
      id: asstId,
      role: 'assistant',
      parts: [],
      status: { type: 'running' },
    };
    this.messages.push(userMsg, asstMsg);
    this.emit();

    const controller = new AbortController();
    this.abort = controller;
    const gen = this.generation;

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
      if (gen !== this.generation) return;
      if (!resp.ok || !resp.body) throw new Error(`AI 服务返回 HTTP ${resp.status}`);

      let gotDone = false;
      await consumeSSE(
        resp,
        (event, raw) => {
          if (gen !== this.generation) return; // 会话已切走，丢弃旧流事件
          const data = raw as Record<string, unknown>;
          switch (event) {
            case 'meta': {
              const sid = data.session_id as string | undefined;
              if (sid) {
                this.sessionId = sid;
                writeSessionId(this.opts.sessionKey, sid);
                this.opts.onSessionId(sid);
              }
              break;
            }
            case 'thinking':
              this.addPart(asstId, { type: 'reasoning', text: String(data.text || '') }, 'append-text');
              break;
            case 'token':
              this.addPart(asstId, { type: 'text', text: String(data.text || '') }, 'append-text');
              break;
            case 'tool_call':
              this.addPart(asstId, { type: 'tool', tool: data }, 'push');
              break;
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
                this.addPart(asstId, { type: 'citation', citation: c }, 'push'),
              );
              break;
            case 'quiz': {
              // 练习题：单独成一个 part，前端渲染成可作答的卡片
              const quiz = data as unknown as QuizPayload;
              if (quiz && Array.isArray(quiz.questions) && quiz.questions.length) {
                this.addPart(asstId, { type: 'quiz', quiz }, 'push');
              }
              break;
            }
            case 'fallback':
              this.opts.onFallback?.(data as { from: string; to: string; message: string });
              break;
            case 'error': {
              // auth / quota 属于不可自愈错误，只提示不自动重试；
              // 其余（agent_error / timeout）由 UI 提供「重试」按钮。
              const message = String(data.message || '对话失败');
              const msg = this.messages.find((m) => m.id === asstId);
              if (msg) {
                msg.status = { type: 'error' };
                msg.error = message;
              }
              this.opts.onErrorBanner?.(message);
              break;
            }
            case 'done': {
              gotDone = true;
              // 旁听接口不逐 token 推送，而是在 done.content 里一次性给全文；
              // 若前面没收到任何 token，就用它补上，否则回答会「凭空消失」。
              const fullContent = String(data.content || '');
              const msg = this.messages.find((m) => m.id === asstId);
              if (msg && fullContent) {
                const hasText = msg.parts.some((p) => p.type === 'text' && (p.text || '').trim());
                if (!hasText) {
                  msg.parts.unshift({ type: 'text', text: fullContent });
                  this.emit();
                }
              }
              break;
            }
            default:
              break;
          }
        },
        controller.signal,
      );

      if (gen !== this.generation) return;
      // 用户主动停止时 stop() 已把状态置为 incomplete，这里不要再覆盖
      if (!controller.signal.aborted) {
        const msg = this.messages.find((m) => m.id === asstId);
        if (msg && msg.status?.type === 'running') {
          if (gotDone) {
            msg.status = { type: 'complete' };
          } else {
            msg.status = { type: 'incomplete' };
            msg.error = '连接中断，可重试';
          }
          this.emit();
        }
        await this.refreshSessions();
      }
    } catch (err) {
      if ((err as Error).name !== 'AbortError' && gen === this.generation) {
        const msg = this.messages.find((m) => m.id === asstId);
        if (msg) {
          msg.status = { type: 'error' };
          msg.error = (err as Error).message;
        }
        this.opts.onErrorBanner?.((err as Error).message);
      }
    } finally {
      if (gen === this.generation) {
        this.abort = null;
        this.emit();
      }
    }
  }

  stop(): void {
    this.abort?.abort();
    this.abort = null;
    const msg = [...this.messages].reverse().find((m) => m.status?.type === 'running');
    if (msg) {
      msg.status = { type: 'incomplete' };
      msg.error = msg.error || '已中断';
    }
    this.emit();
  }

  /**
   * 重试：messageId 可以是失败/中断的助手消息，也可以是用户消息。
   * 内部统一回溯到最近一条用户消息，用它的原文重发 —— 直接拿助手消息的
   * 文本去重发会把「回答」当成「提问」发出去。
   */
  retry(messageId: string): void {
    const idx = this.messages.findIndex((m) => m.id === messageId);
    if (idx < 0) return;
    let userIdx = idx;
    while (userIdx >= 0 && this.messages[userIdx].role !== 'user') {
      userIdx -= 1;
    }
    if (userIdx < 0) return;
    const userMsg = this.messages[userIdx];
    const userText = userMsg.parts
      .filter((p) => p.type === 'text')
      .map((p) => p.text || '')
      .join('');
    if (!userText.trim()) return;
    void this.send(userText, userMsg.id);
  }
}

function newSessionErrorMsg(err: unknown): string {
  return `新建会话失败：${(err as Error).message}`;
}

function switchSessionErrorMsg(err: unknown): string {
  return `切换会话失败：${(err as Error).message}`;
}

function deleteSessionErrorMsg(err: unknown): string {
  return `删除会话失败：${(err as Error).message}`;
}
