import type { Citation } from '../types'

interface Props {
  citations: Citation[]
  activeIdx: number | null
  onSelect: (idx: number) => void
  onClose: () => void
}

export default function CitationPanel({ citations, activeIdx, onSelect, onClose }: Props) {
  return (
    <aside className="flex w-[300px] shrink-0 flex-col border-l border-slate-200 bg-white">
      <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
        <div className="flex items-center gap-1.5">
          <span className="text-[13px] font-semibold">知识来源</span>
          {citations.length > 0 && (
            <span className="rounded-full bg-brand-soft px-1.5 py-0.5 text-[10.5px] font-medium text-brand">
              {citations.length}
            </span>
          )}
        </div>
        <button
          onClick={onClose}
          className="rounded px-1 text-slate-400 transition hover:bg-slate-50 hover:text-slate-600"
          title="收起"
        >
          ×
        </button>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto p-3">
        {citations.length === 0 ? (
          <div className="px-2 py-10 text-center text-[12px] leading-relaxed text-slate-400">
            还没有检索结果
            <br />
            提问后这里会显示命中的课程原文
          </div>
        ) : (
          <div className="space-y-2">
            {citations.map((c) => {
              const active = c.idx === activeIdx
              return (
                <div
                  key={c.chunk_id || c.idx}
                  onClick={() => onSelect(c.idx)}
                  className={`cursor-pointer rounded-xl border p-2.5 transition ${
                    active
                      ? 'border-brand/40 bg-brand-soft'
                      : 'border-slate-200 bg-white hover:border-brand/30 hover:bg-slate-50'
                  }`}
                >
                  <div className="mb-1 flex items-center gap-1.5">
                    <span
                      className={`flex h-[18px] min-w-[18px] items-center justify-center rounded text-[11px] font-semibold ${
                        active ? 'bg-brand text-white' : 'bg-brand-soft text-brand'
                      }`}
                    >
                      {c.idx}
                    </span>
                    <span className="min-w-0 flex-1 truncate text-[12px] font-medium text-ink">
                      {c.chapter}
                      {c.section ? ` · ${c.section}` : ''}
                    </span>
                  </div>
                  <div className="text-[11.5px] leading-relaxed text-slate-600">
                    {active ? c.content : c.snippet}
                  </div>
                  <div className="mt-1.5 flex items-center gap-2 text-[10.5px] text-slate-400">
                    <span>相关度 {(c.score * 100).toFixed(0)}%</span>
                    {c.source && (
                      <>
                        <span className="text-slate-300">·</span>
                        <span className="truncate">{c.source}</span>
                      </>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </aside>
  )
}
