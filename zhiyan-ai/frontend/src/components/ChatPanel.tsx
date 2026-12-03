import type { Citation, Health, Message, Quiz, QuizGrade } from '../types'
import ContextBar from './ContextBar'
import MessageList from './MessageList'
import Composer from './Composer'

interface Props {
  title: string
  health: Health | null
  status: 'idle' | 'thinking' | 'streaming'
  error: string
  messages: Message[]
  citations: Citation[]
  activeCitation: number | null
  showCitations: boolean
  onToggleCitations: () => void
  onSend: (text: string) => void
  onStop: () => void
  onCitationClick: (idx: number) => void
  onQuizSubmit: (quiz: Quiz, answers: Record<string, string>) => Promise<QuizGrade | null>
  sessionId: string | null
  onDismissError: () => void
}

export default function ChatPanel({
  title,
  health,
  status,
  error,
  messages,
  citations,
  activeCitation,
  showCitations,
  onToggleCitations,
  onSend,
  onStop,
  onCitationClick,
  onQuizSubmit,
  sessionId,
  onDismissError,
}: Props) {
  return (
    <main className="flex min-h-0 flex-1 flex-col bg-canvas">
      <ContextBar
        title={title}
        health={health}
        status={status}
        showCitations={showCitations}
        citationCount={citations.length}
        onToggleCitations={onToggleCitations}
      />

      {error && (
        <div className="mx-auto mt-3 flex w-full max-w-chat items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-[13px] text-red-700">
          <span className="mt-0.5 text-sm leading-none">⚠</span>
          <div className="min-w-0 flex-1 break-words">{error}</div>
          <button
            onClick={onDismissError}
            className="shrink-0 rounded px-1 text-red-400 transition hover:bg-red-100 hover:text-red-600"
          >
            ×
          </button>
        </div>
      )}

      <MessageList
        messages={messages}
        status={status}
        activeCitation={activeCitation}
        onCitationClick={onCitationClick}
        onSuggestion={onSend}
        onQuizSubmit={onQuizSubmit}
        sessionId={sessionId}
      />

      <Composer status={status} onSend={onSend} onStop={onStop} />
    </main>
  )
}
