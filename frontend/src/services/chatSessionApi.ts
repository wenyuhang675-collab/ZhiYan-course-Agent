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
