import { useState } from 'react'
import type { ToolCall } from '../types'

const TOOL_LABELS: Record<string, string> = {
  search_course: '检索课程知识库',
  get_chapter_outline: '读取章节大纲',
  generate_quiz: '生成练习题',
  save_learning_note: '记录学习画像',
  get_learning_profile: '读取学习画像',
}

export default function ToolCallCard({ call }: { call: ToolCall }) {
  const [open, setOpen] = useState(false)
  const label = TOOL_LABELS[call.name] ?? call.name
  const done = call.ok !== undefined
  const args = Object.entries(call.args ?? {})

  return (
    <div className="rounded-xl border border-slate-200 bg-white/60">
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-1.5 px-2.5 py-1.5 text-left text-[11.5px] text-slate-500 transition hover:text-brand"
      >
        <span className="text-[11px]">{done ? '⚙' : '◌'}</span>
        <span className="font-medium">{label}</span>
        {args.length > 0 && (
          <span className="min-w-0 flex-1 truncate text-slate-400">
            {String(args[0][1]).slice(0, 40)}
          </span>
        )}
        {call.latency_ms !== undefined && (
          <span className="shrink-0 text-[10.5px] text-slate-400">{call.latency_ms}ms</span>
        )}
        <span className="shrink-0 text-[10px] text-slate-400">{open ? '▾' : '▸'}</span>
      </button>

      {open && (
        <div className="border-t border-slate-100 px-2.5 py-2 text-[11.5px] leading-relaxed">
          {args.length > 0 && (
            <div className="mb-1.5">
              <div className="mb-0.5 text-[10.5px] font-medium uppercase tracking-wide text-slate-400">
                参数
              </div>
              <pre className="overflow-x-auto whitespace-pre-wrap rounded-md bg-slate-50 px-2 py-1.5 font-mono text-[11px] text-slate-600">
                {JSON.stringify(call.args, null, 2)}
              </pre>
            </div>
          )}
          {call.preview && (
            <div>
              <div className="mb-0.5 text-[10.5px] font-medium uppercase tracking-wide text-slate-400">
                结果
              </div>
              <pre className="max-h-40 overflow-auto whitespace-pre-wrap rounded-md bg-slate-50 px-2 py-1.5 font-mono text-[11px] text-slate-600">
                {call.preview}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
