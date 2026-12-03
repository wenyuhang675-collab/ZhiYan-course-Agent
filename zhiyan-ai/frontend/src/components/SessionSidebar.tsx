import type { Session } from '../types'

interface Props {
  sessions: Session[]
  activeId: string | null
  profile: Record<string, string>
  onSelect: (id: string) => void
  onNew: () => void
  onDelete: (id: string) => void
}

export default function SessionSidebar({
  sessions,
  activeId,
  profile,
  onSelect,
  onNew,
  onDelete,
}: Props) {
  const profileEntries = Object.entries(profile)

  return (
    <aside className="flex w-[264px] shrink-0 flex-col border-r border-slate-200 bg-white">
      <div className="px-4 pb-3 pt-5">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-brand text-[15px] font-bold text-white">
            知
          </div>
          <div className="min-w-0">
            <div className="text-[15px] font-semibold leading-tight">知言</div>
            <div className="truncate text-[11px] text-muted">课程学习助手</div>
          </div>
        </div>
        <button
          onClick={onNew}
          className="mt-4 flex w-full items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white py-2 text-[13px] font-medium text-ink transition hover:border-brand/40 hover:bg-brand-soft hover:text-brand"
        >
          <span className="text-base leading-none">+</span>
          新对话
        </button>
      </div>

      <div className="px-4 pb-1 pt-1">
        <div className="text-[11px] font-medium uppercase tracking-wide text-slate-400">历史会话</div>
      </div>

      <nav className="min-h-0 flex-1 overflow-y-auto px-2 pb-2">
        {sessions.length === 0 && (
          <div className="px-2 py-6 text-center text-[12px] leading-relaxed text-slate-400">
            还没有对话
            <br />
            点「新对话」开始
          </div>
        )}
        {sessions.map((s) => {
          const active = s.id === activeId
          return (
            <div
              key={s.id}
              className={`group mb-0.5 flex cursor-pointer items-center gap-1 rounded-lg px-2.5 py-2 text-[13px] transition ${
                active ? 'bg-brand-soft text-brand' : 'text-slate-600 hover:bg-slate-50'
              }`}
              onClick={() => onSelect(s.id)}
            >
              <span className="min-w-0 flex-1 truncate">{s.title || '新对话'}</span>
              {typeof s.message_count === 'number' && s.message_count > 0 && (
                <span className="shrink-0 text-[11px] text-slate-400">{s.message_count}</span>
              )}
              <button
                onClick={(e) => {
                  e.stopPropagation()
                  onDelete(s.id)
                }}
                title="删除会话"
                className="hidden h-5 w-5 shrink-0 items-center justify-center rounded text-slate-400 transition hover:bg-red-50 hover:text-red-500 group-hover:flex"
              >
                ×
              </button>
            </div>
          )
        })}
      </nav>

      <div className="border-t border-slate-100 p-3">
        <div className="mb-2 flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wide text-slate-400">
          <span className="text-sm leading-none">🧠</span>
          长期记忆
        </div>
        {profileEntries.length === 0 ? (
          <div className="text-[12px] leading-relaxed text-slate-400">
            还没有记录学习目标
            <br />
            试试说「记住我要重点复习 RRF」
          </div>
        ) : (
          <ul className="space-y-1.5">
            {profileEntries.map(([k, v]) => (
              <li key={k} className="rounded-lg bg-slate-50 px-2.5 py-1.5">
                <div className="text-[11px] font-medium text-brand">{k}</div>
                <div className="mt-0.5 line-clamp-3 text-[12px] leading-snug text-slate-600">{v}</div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </aside>
  )
}
