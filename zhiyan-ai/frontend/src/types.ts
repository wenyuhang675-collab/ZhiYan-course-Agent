/** SSE 事件契约与共享类型定义。 */
export interface Citation {
  idx: number
  chunk_id: string
  chapter: string
  section: string
  source: string
  snippet: string
  content: string
  score: number
}

export interface ToolCall {
  id: string
  name: string
  args: Record<string, unknown>
  ok?: boolean
  preview?: string
  latency_ms?: number
}

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  citations: Citation[]
  tool_calls: ToolCall[]
  quizzes?: Quiz[]
  thinking?: string
  created_at?: number
  streaming?: boolean
  error?: string
}

export interface Session {
  id: string
  title: string
  course_id?: string
  updated_at: number
  message_count?: number
}

export interface Health {
  ok: boolean
  llm: { ok: boolean; model: string; error?: string }
  retrieval: { mode: string; backend: string; dim: number }
  index: { chunks: number; built_at?: string; error?: string }
}

export interface MetaInfo {
  session_id: string
  course_id: string
  llm: { model: string }
  retrieval: { mode: string; backend: string; dim: number; index_chunks?: number }
}

export interface MemoryInfo {
  history_turns: number
  has_summary: boolean
  profile_keys: string[]
}

/** 后端推送的 SSE 事件（event: xxx / data: json） */
export type SseEvent =
  | { event: 'meta'; data: MetaInfo }
  | { event: 'memory'; data: MemoryInfo }
  | { event: 'thinking'; data: { text: string } }
  | { event: 'tool_call'; data: ToolCall }
  | { event: 'tool_result'; data: ToolCall }
  | { event: 'citations'; data: Citation[] }
  | { event: 'token'; data: { text: string } }
  | { event: 'quiz'; data: Quiz }
  | { event: 'done'; data: { message_id: string; content: string } }
  | { event: 'error'; data: { code: string; message: string } }

// ---- 交互式练习题

export interface QuizQuestion {
  id: string
  type: 'single' | 'short'
  stem: string
  options: string[]
  answer: string
  explanation: string
  reference: number[]
}

export interface Quiz {
  id: string
  chapter: string
  difficulty: string
  questions: QuizQuestion[]
  citations?: Citation[]
}

export interface QuizResult {
  id: string
  correct: boolean
  feedback: string
  expected: string
  explanation: string
}

export interface QuizGrade {
  score: number
  correct: number
  total: number
  results: QuizResult[]
  profile?: Record<string, string>
}