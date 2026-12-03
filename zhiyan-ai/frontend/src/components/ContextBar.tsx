import type { Health } from '../types'

interface Props {
  title: string
  health: Health | null
  status: 'idle' | 'thinking' | 'streaming'
  showCitations: boolean
  citationCount: number
  onToggleCitations: () => void
}

const STATUS_TEXT: Record<Props['status'], string> = {
  idle: '',
  thinking: '正在检索课程资料…',
  streaming: '正在生成回答…',
}

export default function ContextBar({
  title,
  health,
  status,
  showCitations,
  citationCount,
  onToggleCitations,
}: Props) {
  const mode = health?.retrieval.mode === 'hybrid' ? '混合检索' : 'BM25'
  const llmOk = health?.llm.ok ?? false

  return (
    <header className="shrink-0 border-b border-slate-200 bg-white/80 backdrop-blur">
      <div className="mx-auto flex w-full max-w-chat items-center gap-3 px-5 py-2.5">
        <div className="min-w-0 flex-1">
          <div className="truncate text-[14px] font-semibold leading-tight text-ink">{title}</div>
          <div className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-muted">
            <span className="inline-flex items-center gap-1">
              <span className="text-[10px]">📚</span>
              All-in-RAG
            </span>
            <span className="text-slate-300">·</span>
            <span>{mode}</span>
            <span className="text-slate-300">·</span>
            <span>Chroma</span>
            <span className="text-slate-300">·</span>
            <span>bge-zh</span>
            {health && (
              <>
                <span className="text-slate-300">·</span>
                <span
                  className={llmOk ? 'text-emerald-600' : 'text-amber-600'}
                  title={health.llm.error || ''}
                >
                  {llmOk ? '●' : '○'} {health.llm.model || '模型未配置'}
                </span>
              </>
            )}
            {health && health.index.chunks > 0 && (
              <>
                <span className="text-slate-300">·</span>
                <span>{health.index.chunks} 块</span>
              </>
            )}
          </div>
        </div>

        {STATUS_TEXT[status] && (
          <div className="flex shrink-0 items-center gap-1.5 rounded-full bg-brand-soft px-2.5 py-1 text-[11px] font-medium text-brand">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-brand" />
            {STATUS_TEXT[status]}
          </div>
        )}

        <button
          onClick={onToggleCitations}
          className={`shrink-0 rounded-lg border px-2.5 py-1 text-[11px] transition ${
            showCitations
              ? 'border-brand/30 bg-brand-soft text-brand'
              : 'border-slate-200 text-slate-500 hover:border-brand/30 hover:text-brand'
          }`}
        >
          知识来源{citationCount > 0 ? ` ${citationCount}` : ''}
        </button>
      </div>
    </header>
  )
}
