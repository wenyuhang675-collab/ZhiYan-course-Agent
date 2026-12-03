import { useState, type ReactNode } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { Message, Quiz, QuizGrade } from '../types'
import QuizCard from './QuizCard'
import ToolCallCard from './ToolCallCard'

interface Props {
  message: Message
  activeCitation: number | null
  onCitationClick: (idx: number) => void
  onQuizSubmit: (quiz: Quiz, answers: Record<string, string>) => Promise<QuizGrade | null>
  sessionId: string | null
}

/** Markdown 渲染；正文里的 [n] 会变成可点击的引用 chip。 */
export default function AssistantMessage({
  message,
  activeCitation,
  onCitationClick,
  onQuizSubmit,
  sessionId,
}: Props) {
  const [thinkingOpen, setThinkingOpen] = useState(false)
  const [copied, setCopied] = useState(false)

  const citeIndexes = new Set(message.citations.map((c) => c.idx))

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(message.content)
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    } catch {
      /* 剪贴板不可用时忽略 */
    }
  }

  /** 把纯文本里的 [n] 切成可点击 chip。 */
  const renderChildren = (children: ReactNode): ReactNode => {
    if (typeof children === 'string') {
      return splitCitations(children, citeIndexes, activeCitation, onCitationClick)
    }
    if (Array.isArray(children)) {
      return children.map((child, i) => <span key={i}>{renderChildren(child)}</span>)
    }
    return children
  }

  return (
    <div className="group">
      <div className="mb-1.5 flex items-center gap-1.5">
        <div className="flex h-5 w-5 items-center justify-center rounded-md bg-brand-soft text-[11px] font-bold text-brand">
          知
        </div>
        <span className="text-[11px] font-medium text-slate-400">知言</span>
        {message.content && !message.streaming && (
          <button
            onClick={() => void copy()}
            className="invisible ml-1 rounded px-1 text-[11px] text-slate-400 transition hover:text-brand group-hover:visible"
          >
            {copied ? '已复制' : '复制'}
          </button>
        )}
      </div>

      {message.tool_calls.length > 0 && (
        <div className="mb-2 space-y-1.5">
          {message.tool_calls.map((t) => (
            <ToolCallCard key={t.id} call={t} />
          ))}
        </div>
      )}

      {(message.quizzes ?? []).length > 0 && (
        <div className="mb-2 space-y-1">
          {(message.quizzes ?? []).map((q) => (
            <QuizCard key={q.id} quiz={q} sessionId={sessionId} onSubmit={onQuizSubmit} />
          ))}
        </div>
      )}

      {message.thinking && (
        <div className="mb-2">
          <button
            onClick={() => setThinkingOpen((v) => !v)}
            className="flex items-center gap-1 text-[11px] text-slate-400 transition hover:text-brand"
          >
            <span>{thinkingOpen ? '▾' : '▸'}</span>
            💭 {message.streaming ? '思考中…' : '查看思考过程'}
          </button>
          {thinkingOpen && (
            <div className="mt-1 max-h-52 overflow-y-auto whitespace-pre-wrap rounded-lg border border-slate-100 bg-slate-50 px-2.5 py-2 text-[11.5px] leading-relaxed text-slate-500">
              {message.thinking}
            </div>
          )}
        </div>
      )}

      {message.error ? (
        <div className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-[13px] text-red-700">
          生成失败：{message.error}
        </div>
      ) : message.content ? (
        <div className={`msg-prose text-ink ${message.streaming ? 'stream-cursor' : ''}`}>
          <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            components={{
              p: ({ children }) => <p>{renderChildren(children)}</p>,
              li: ({ children }) => <li>{renderChildren(children)}</li>,
              strong: ({ children }) => <strong>{renderChildren(children)}</strong>,
              em: ({ children }) => <em>{renderChildren(children)}</em>,
              td: ({ children }) => <td>{renderChildren(children)}</td>,
            }}
          >
            {message.content}
          </ReactMarkdown>
        </div>
      ) : message.streaming ? (
        <div className="stream-cursor text-[15px] text-ink" />
      ) : null}
    </div>
  )
}

/** 把 "分块有硬约束[1][2]" 里的角标切成可点击节点。 */
function splitCitations(
  text: string,
  known: Set<number>,
  active: number | null,
  onClick: (idx: number) => void,
): ReactNode {
  const parts: ReactNode[] = []
  const re = /\[(\d{1,2})\]/g
  let last = 0
  let match: RegExpExecArray | null
  let key = 0

  while ((match = re.exec(text)) !== null) {
    const idx = Number(match[1])
    if (!known.has(idx)) continue
    if (match.index > last) parts.push(text.slice(last, match.index))
    parts.push(
      <span
        key={`c${key++}`}
        role="button"
        tabIndex={0}
        className={`cite-chip ${active === idx ? 'cite-chip-active' : ''}`}
        onClick={() => onClick(idx)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') onClick(idx)
        }}
      >
        {idx}
      </span>,
    )
    last = match.index + match[0].length
  }
  if (last < text.length) parts.push(text.slice(last))
  return parts.length > 0 ? parts : text
}
