import { useEffect, useRef, useState } from 'react'

interface Props {
  status: 'idle' | 'thinking' | 'streaming'
  onSend: (text: string) => void
  onStop: () => void
}

export default function Composer({ status, onSend, onStop }: Props) {
  const [value, setValue] = useState('')
  const ref = useRef<HTMLTextAreaElement>(null)
  const busy = status !== 'idle'

  useEffect(() => {
    if (ref.current) {
      ref.current.style.height = 'auto'
      ref.current.style.height = `${Math.min(ref.current.scrollHeight, 160)}px`
    }
  }, [value])

  const submit = () => {
    const text = value.trim()
    if (!text || busy) return
    onSend(text)
    setValue('')
  }

  return (
    <div className="shrink-0 border-t border-slate-200 bg-white">
      <div className="mx-auto w-full max-w-chat px-5 py-3">
        <div className="flex items-end gap-2 rounded-2xl border border-slate-200 bg-white px-3 py-2 transition focus-within:border-brand/50 focus-within:ring-2 focus-within:ring-brand/10">
          <textarea
            ref={ref}
            rows={1}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault()
                submit()
              }
            }}
            placeholder="问点什么…（Enter 发送，Shift+Enter 换行）"
            className="max-h-40 min-h-[24px] flex-1 resize-none bg-transparent text-[14.5px] leading-[1.6] text-ink outline-none placeholder:text-slate-400"
          />
          {busy ? (
            <button
              onClick={onStop}
              className="shrink-0 rounded-xl bg-slate-800 px-3.5 py-1.5 text-[13px] font-medium text-white transition hover:bg-slate-700"
            >
              停止
            </button>
          ) : (
            <button
              onClick={submit}
              disabled={!value.trim()}
              className="shrink-0 rounded-xl bg-brand px-3.5 py-1.5 text-[13px] font-medium text-white transition hover:bg-indigo-600 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-400"
            >
              发送
            </button>
          )}
        </div>
        <div className="mt-1.5 text-center text-[10.5px] text-slate-400">
          回答基于课程讲义检索，引用可在右侧核对
        </div>
      </div>
    </div>
  )
}
