/** REST 封装与 SSE 流解析。 */
import type { Health, Message, Quiz, QuizGrade, Session, SseEvent } from './types'

const BASE = ''

class ApiError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'ApiError'
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let resp: Response
  try {
    resp = await fetch(`${BASE}${path}`, init)
  } catch {
    throw new ApiError('后端服务未启动，请先运行 scripts\\start.ps1')
  }
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`
    try {
      const body = (await resp.json()) as { detail?: string }
      if (body.detail) detail = body.detail
    } catch {
      /* 忽略非 JSON 响应 */
    }
    throw new ApiError(detail)
  }
  return (await resp.json()) as T
}

export const api = {
  health: () => request<Health>('/api/health'),

  listSessions: () => request<{ sessions: Session[] }>('/api/sessions'),

  createSession: (courseId = 'all-in-rag') =>
    request<{ id: string; title: string }>('/api/sessions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ course_id: courseId }),
    }),

  deleteSession: (id: string) =>
    request<{ deleted: string }>(`/api/sessions/${id}`, { method: 'DELETE' }),

  getMessages: (id: string) => request<{ messages: Message[] }>(`/api/sessions/${id}/messages`),

  getProfile: () => request<{ profile: Record<string, string> }>('/api/profile'),

  submitQuiz: (sessionId: string, quiz: Quiz, answers: Record<string, string>) =>
    request<QuizGrade>('/api/quiz/submit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: sessionId, quiz, answers }),
    }),
}

export interface StreamHandlers {
  onEvent: (event: SseEvent) => void
  onError: (message: string) => void
  onFinish: () => void
}

/**
 * 发起对话并按 SSE 解析事件。
 * 返回一个 abort 函数，用于「停止生成」。
 */
export function streamChat(
  payload: { session_id: string | null; message: string; course_id?: string },
  handlers: StreamHandlers,
): () => void {
  const controller = new AbortController()

  void (async () => {
    try {
      const resp = await fetch(`${BASE}/api/chat/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
        signal: controller.signal,
      })

      if (!resp.ok || !resp.body) {
        handlers.onError(`后端返回 HTTP ${resp.status}`)
        handlers.onFinish()
        return
      }

      const reader = resp.body.getReader()
      const decoder = new TextDecoder('utf-8')
      let buffer = ''

      const dispatch = (rawBlock: string) => {
        const lines = rawBlock.split('\n')
        let eventName = 'message'
        const dataLines: string[] = []
        for (const line of lines) {
          if (line.startsWith('event:')) {
            eventName = line.slice(6).trim()
          } else if (line.startsWith('data:')) {
            dataLines.push(line.slice(5).trim())
          }
        }
        if (dataLines.length === 0) return
        let parsed: unknown
        try {
          parsed = JSON.parse(dataLines.join('\n'))
        } catch {
          return
        }
        handlers.onEvent({ event: eventName, data: parsed } as SseEvent)
      }

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })

        let sep = buffer.indexOf('\n\n')
        while (sep !== -1) {
          const block = buffer.slice(0, sep)
          buffer = buffer.slice(sep + 2)
          if (block.trim()) dispatch(block)
          sep = buffer.indexOf('\n\n')
        }
      }
      if (buffer.trim()) dispatch(buffer)
    } catch (err) {
      if ((err as Error).name === 'AbortError') {
        // 用户主动停止，不算错误
      } else if (err instanceof Error && err.message.includes('fetch')) {
        handlers.onError('后端服务未启动，请先运行 scripts\\start.ps1')
      } else {
        handlers.onError(`请求失败：${(err as Error).message}`)
      }
    } finally {
      handlers.onFinish()
    }
  })()

  return () => controller.abort()
}
