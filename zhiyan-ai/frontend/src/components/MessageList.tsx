import { useEffect, useRef } from 'react'
import type { Message, Quiz, QuizGrade } from '../types'
import AssistantMessage from './AssistantMessage'

interface Props {
  messages: Message[]
  status: 'idle' | 'thinking' | 'streaming'
  activeCitation: number | null
  onCitationClick: (idx: number) => void
  onSuggestion: (text: string) => void
  onQuizSubmit: (quiz: Quiz, answers: Record<string, string>) => Promise<QuizGrade | null>
  sessionId: string | null
}

const SUGGESTIONS = [
  '什么是 RAG 的双阶段架构？',
  '为什么分块大小有硬约束？',
  '给我出 3 道第 2 章的练习题',
  '我之前学到哪了？',
]

export default function MessageList({
  messages,
  status,
  activeCitation,
  onCitationClick,
  onSuggestion,
  onQuizSubmit,
  sessionId,
}: Props) {
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages, status])

  const isEmpty = messages.length === 1 && messages[0].id === 'welcome'

  return (
    <div className="min-h-0 flex-1 overflow-y-auto">
      <div className="mx-auto w-full max-w-chat px-5 py-5">
        {isEmpty && (
          <div className="mb-6">
            <div className="mb-4 flex items-center gap-2.5">
              <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-brand text-lg font-bold text-white">
                知
              </div>
              <div>
                <div className="text-[17px] font-semibold leading-tight">知言</div>
                <div className="text-[12px] text-muted">All-in-RAG 课程学习助手</div>
              </div>
            </div>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {SUGGESTIONS.map((q) => (
                <button
                  key={q}
                  onClick={() => onSuggestion(q)}
                  className="rounded-xl border border-slate-200 bg-white px-3.5 py-3 text-left text-[13px] leading-snug text-slate-600 transition hover:border-brand/40 hover:bg-brand-soft hover:text-brand"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="space-y-5">
          {messages.map((m) => (
            <MessageRow
              key={m.id}
              message={m}
              activeCitation={activeCitation}
              onCitationClick={onCitationClick}
              onQuizSubmit={onQuizSubmit}
              sessionId={sessionId}
            />
          ))}
        </div>

        {status === 'thinking' && (
          <div className="mt-4 flex items-center gap-2 text-[13px] text-muted">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-brand" />
            正在检索课程资料…
          </div>
        )}

        <div ref={bottomRef} className="h-1" />
      </div>
    </div>
  )
}

function MessageRow({
  message,
  activeCitation,
  onCitationClick,
  onQuizSubmit,
  sessionId,
}: {
  message: Message
  activeCitation: number | null
  onCitationClick: (idx: number) => void
  onQuizSubmit: (quiz: Quiz, answers: Record<string, string>) => Promise<QuizGrade | null>
  sessionId: string | null
}) {
  if (message.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-br-md bg-brand px-4 py-2.5 text-[15px] leading-[1.7] text-white whitespace-pre-wrap break-words">
          {message.content}
        </div>
      </div>
    )
  }
  return (
    <AssistantMessage
      message={message}
      activeCitation={activeCitation}
      onCitationClick={onCitationClick}
      onQuizSubmit={onQuizSubmit}
      sessionId={sessionId}
    />
  )
}
