import { useEffect, useMemo, useRef, useState } from 'react'
import type { Citation, Health, Message, Quiz, QuizGrade, Session } from './types'
import { api, streamChat } from './api'
import SessionSidebar from './components/SessionSidebar'
import ChatPanel from './components/ChatPanel'
import CitationPanel from './components/CitationPanel'

const WELCOME: Message = {
  id: 'welcome',
  role: 'assistant',
  content:
    '我是**知言**，这门《All-in-RAG》课程的 AI 学习助手。\n\n我可以：\n- 检索课程讲义并给出**可溯源的答案**\n- 查看章节结构、规划学习路径\n- 针对某一章**出练习题**\n- 记住你的学习目标与进度\n\n试试下面的问题，或者直接提问。',
  citations: [],
  tool_calls: [],
}

export default function App() {
  const [sessions, setSessions] = useState<Session[]>([])
  const [activeId, setActiveId] = useState<string | null>(null)
  const [messages, setMessages] = useState<Message[]>([WELCOME])
  const [citations, setCitations] = useState<Citation[]>([])
  const [activeCitation, setActiveCitation] = useState<number | null>(null)
  const [profile, setProfile] = useState<Record<string, string>>({})
  const [health, setHealth] = useState<Health | null>(null)
  const [status, setStatus] = useState<'idle' | 'thinking' | 'streaming'>('idle')
  const [error, setError] = useState<string>('')
  const [showCitations, setShowCitations] = useState(true)
  const abortRef = useRef<(() => void) | null>(null)
  // 首次提问时后端会返回新 session_id，我们要 setActiveId 来绑定会话，
  // 但这不能触发「切换会话重载历史」——否则会把正在流式渲染的消息覆盖掉。
  const skipReloadRef = useRef<string | null>(null)
  // 消息快照，用于在 effect 里同步判断「是否正在流式输出」
  const messagesRef = useRef<Message[]>([WELCOME])
  // token 缓冲：把高频 token 合并到每帧一次 setState，避免逐 token 重渲染导致卡顿
  const tokenBufRef = useRef<{ id: string; text: string }>({ id: '', text: '' })
  const rafRef = useRef<number | null>(null)
  const statusRef = useRef<'idle' | 'thinking' | 'streaming'>('idle')

  // ---- 初始化：健康检查 + 会话列表 + 画像
  useEffect(() => {
    void (async () => {
      try {
        const [h, s, p] = await Promise.all([api.health(), api.listSessions(), api.getProfile()])
        setHealth(h)
        setSessions(s.sessions)
        setProfile(p.profile)
      } catch (err) {
        setError((err as Error).message)
      }
    })()
  }, [])

  // 保持 ref 与 state 同步（供 effect 里做同步判断）
  useEffect(() => {
    messagesRef.current = messages
  }, [messages])

  // ---- 切换会话：加载历史消息
  useEffect(() => {
    // 保护一：只要有消息正在流式输出，就绝不重载（StrictMode 双执行也挡得住）
    if (messagesRef.current.some((m) => m.streaming)) return
    // 保护二：刚由本轮对话自动创建的会话，不需要再从库里拉
    if (activeId && skipReloadRef.current === activeId) return
    if (!activeId) {
      setMessages([WELCOME])
      setCitations([])
      return
    }
    void (async () => {
      try {
        const res = await api.getMessages(activeId)
        const hist = res.messages
        setMessages(hist.length > 0 ? hist : [WELCOME])
        const lastCites = hist.length > 0 ? hist[hist.length - 1].citations ?? [] : []
        setCitations(lastCites)
      } catch (err) {
        setError((err as Error).message)
      }
    })()
  }, [activeId])

  const refreshSessions = async () => {
    try {
      const res = await api.listSessions()
      setSessions(res.sessions)
    } catch {
      /* 静默失败，不打断对话 */
    }
  }

  const refreshProfile = async () => {
    try {
      const res = await api.getProfile()
      setProfile(res.profile)
    } catch {
      /* 静默失败 */
    }
  }

  // ---- 新建会话
  const handleNewSession = async () => {
    try {
      const created = await api.createSession()
      await refreshSessions()
      setActiveId(created.id)
      setMessages([WELCOME])
      setCitations([])
    } catch (err) {
      setError((err as Error).message)
    }
  }

  // ---- 删除会话
  const handleDeleteSession = async (id: string) => {
    try {
      await api.deleteSession(id)
      if (activeId === id) {
        setActiveId(null)
        setMessages([WELCOME])
        setCitations([])
      }
      await refreshSessions()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  // ---- 发送消息
  const handleSend = (text: string) => {
    const content = text.trim()
    if (!content || status !== 'idle') return

    setError('')
    setCitations([])
    setActiveCitation(null)
    const userMsg: Message = {
      id: `u-${Date.now()}`,
      role: 'user',
      content,
      citations: [],
      tool_calls: [],
    }
    const assistantMsg: Message = {
      id: `a-${Date.now()}`,
      role: 'assistant',
      content: '',
      citations: [],
      tool_calls: [],
      thinking: '',
      streaming: true,
    }
    setMessages((prev) => [...prev, userMsg, assistantMsg])
    statusRef.current = 'thinking'
    setStatus('thinking')

    let sessionId = activeId

    const patchAssistant = (patch: Partial<Message>) => {
      setMessages((prev) =>
        prev.map((m) => (m.id === assistantMsg.id ? { ...m, ...patch } : m)),
      )
    }

    const abort = streamChat(
      { session_id: sessionId, message: content, course_id: 'all-in-rag' },
      {
        onEvent: (evt) => {
          switch (evt.event) {
            case 'meta': {
              sessionId = evt.data.session_id
              if (!activeId) {
                skipReloadRef.current = evt.data.session_id
                setActiveId(evt.data.session_id)
              }
              setHealth((prev) =>
                prev
                  ? {
                      ...prev,
                      llm: { ok: true, model: evt.data.llm.model },
                      retrieval: { ...prev.retrieval, ...evt.data.retrieval },
                      index: { ...prev.index, chunks: evt.data.retrieval.index_chunks ?? prev.index.chunks },
                    }
                  : prev,
              )
              break
            }
            case 'thinking': {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantMsg.id
                    ? { ...m, thinking: (m.thinking ?? '') + evt.data.text }
                    : m,
                ),
              )
              break
            }
            case 'tool_call': {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantMsg.id
                    ? { ...m, tool_calls: [...m.tool_calls, evt.data] }
                    : m,
                ),
              )
              break
            }
            case 'tool_result': {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantMsg.id
                    ? {
                        ...m,
                        tool_calls: m.tool_calls.map((t) =>
                          t.id === evt.data.id
                            ? { ...t, ok: evt.data.ok, preview: evt.data.preview, latency_ms: evt.data.latency_ms }
                            : t,
                        ),
                      }
                    : m,
                ),
              )
              break
            }
            case 'quiz': {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantMsg.id
                    ? { ...m, quizzes: [...(m.quizzes ?? []), evt.data] }
                    : m,
                ),
              )
              break
            }
            case 'citations': {
              setCitations(evt.data)
              patchAssistant({ citations: evt.data })
              break
            }
            case 'token': {
              if (statusRef.current !== 'streaming') {
                statusRef.current = 'streaming'
                setStatus('streaming')
              }
              // 累积到缓冲区，每帧只触发一次 setState（避免逐 token 重渲染卡死）
              const buf = tokenBufRef.current
              if (buf.id !== assistantMsg.id) {
                buf.id = assistantMsg.id
                buf.text = ''
              }
              buf.text += evt.data.text
              if (rafRef.current === null) {
                rafRef.current = requestAnimationFrame(() => {
                  rafRef.current = null
                  const pending = tokenBufRef.current
                  tokenBufRef.current = { id: pending.id, text: '' }
                  if (!pending.text) return
                  setMessages((prev) =>
                    prev.map((m) =>
                      m.id === pending.id ? { ...m, content: m.content + pending.text } : m,
                    ),
                  )
                })
              }
              break
            }
            case 'done': {
              // 刷出剩余缓冲
              const left = tokenBufRef.current
              tokenBufRef.current = { id: left.id, text: '' }
              statusRef.current = 'idle'
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantMsg.id
                    ? {
                        ...m,
                        streaming: false,
                        content: (m.content + left.text) || evt.data.content,
                      }
                    : m,
                ),
              )
              void refreshSessions()
              void refreshProfile()
              break
            }
            case 'error': {
              patchAssistant({ streaming: false, error: evt.data.message })
              setError(evt.data.message)
              break
            }
            default:
              break
          }
        },
        onError: (msg) => {
          setError(msg)
          patchAssistant({ streaming: false, error: msg })
        },
        onFinish: () => {
          if (rafRef.current !== null) {
            cancelAnimationFrame(rafRef.current)
            rafRef.current = null
          }
          statusRef.current = 'idle'
          tokenBufRef.current = { id: '', text: '' }
          setStatus('idle')
          abortRef.current = null
        },
      },
    )
    abortRef.current = abort
  }

  /** 提交练习题作答，由后端判分并回写学习画像。 */
  const handleQuizSubmit = async (
    quiz: Quiz,
    answers: Record<string, string>,
  ): Promise<QuizGrade | null> => {
    if (!activeId) return null
    try {
      const grade = await api.submitQuiz(activeId, quiz, answers)
      if (grade.profile) setProfile(grade.profile)
      return grade
    } catch (err) {
      setError((err as Error).message)
      return null
    }
  }

  const handleStop = () => {
    abortRef.current?.()
    abortRef.current = null
    setStatus('idle')
    setMessages((prev) =>
      prev.map((m) => (m.streaming ? { ...m, streaming: false, content: m.content || '（已中断）' } : m)),
    )
  }

  const handleCitationClick = (idx: number) => {
    setActiveCitation(idx)
    setShowCitations(true)
  }

  const currentTitle = useMemo(() => {
    const s = sessions.find((x) => x.id === activeId)
    return s?.title ?? '新对话'
  }, [sessions, activeId])

  return (
    <div className="flex h-full w-full overflow-hidden">
      <SessionSidebar
        sessions={sessions}
        activeId={activeId}
        profile={profile}
        onSelect={setActiveId}
        onNew={handleNewSession}
        onDelete={handleDeleteSession}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <ChatPanel
          title={currentTitle}
          health={health}
          status={status}
          error={error}
          messages={messages}
          citations={citations}
          activeCitation={activeCitation}
          showCitations={showCitations}
          onToggleCitations={() => setShowCitations((v) => !v)}
          onSend={handleSend}
          onStop={handleStop}
          onCitationClick={handleCitationClick}
          onQuizSubmit={handleQuizSubmit}
          sessionId={activeId}
          onDismissError={() => setError('')}
        />
      </div>

      {showCitations && (
        <CitationPanel
          citations={citations}
          activeIdx={activeCitation}
          onSelect={setActiveCitation}
          onClose={() => setShowCitations(false)}
        />
      )}
    </div>
  )
}
