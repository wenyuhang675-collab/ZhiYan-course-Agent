import { useState } from 'react'
import type { Quiz, QuizGrade } from '../types'

interface Props {
  quiz: Quiz
  sessionId: string | null
  onSubmit: (quiz: Quiz, answers: Record<string, string>) => Promise<QuizGrade | null>
}

const LETTERS = ['A', 'B', 'C', 'D', 'E', 'F']

export default function QuizCard({ quiz, sessionId, onSubmit }: Props) {
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [submitting, setSubmitting] = useState(false)
  const [graded, setGraded] = useState<QuizGrade | null>(null)
  const [collapsed, setCollapsed] = useState(false)

  const questions = quiz.questions ?? []
  const answeredCount = questions.filter((q) => (answers[q.id] ?? '').trim()).length
  const allAnswered = questions.length > 0 && answeredCount === questions.length
  const resultById = new Map((graded?.results ?? []).map((r) => [r.id, r]))

  const setAnswer = (qid: string, value: string) => {
    if (graded) return
    setAnswers((prev) => ({ ...prev, [qid]: value }))
  }

  const submit = async () => {
    if (!allAnswered || submitting || !sessionId) return
    setSubmitting(true)
    const res = await onSubmit(quiz, answers)
    setSubmitting(false)
    if (res) setGraded(res)
  }

  const retry = () => {
    setAnswers({})
    setGraded(null)
  }

  return (
    <div className="my-2.5 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-center gap-2 border-b border-slate-100 bg-slate-50/70 px-3.5 py-2.5">
        <span className="text-[13px]">📝</span>
        <div className="min-w-0 flex-1">
          <div className="truncate text-[13px] font-semibold text-ink">
            {quiz.chapter} · 练习
          </div>
          <div className="mt-0.5 flex items-center gap-1.5 text-[11px] text-muted">
            <span>{questions.length} 题</span>
            <span className="text-slate-300">·</span>
            <span>{quiz.difficulty || '中等'}</span>
            {graded && (
              <>
                <span className="text-slate-300">·</span>
                <span className={graded.score >= 60 ? 'font-medium text-emerald-600' : 'font-medium text-amber-600'}>
                  得分 {graded.score} 分（{graded.correct}/{graded.total}）
                </span>
              </>
            )}
          </div>
        </div>
        <button
          onClick={() => setCollapsed((v) => !v)}
          className="shrink-0 rounded px-1.5 text-[11px] text-slate-400 transition hover:text-brand"
        >
          {collapsed ? '展开' : '收起'}
        </button>
      </div>

      {!collapsed && (
        <div className="space-y-4 p-3.5">
          {questions.map((q, qi) => {
            const res = resultById.get(q.id)
            const chosen = answers[q.id] ?? ''
            return (
              <div key={q.id}>
                <div className="mb-1.5 flex items-start gap-1.5">
                  <span className="mt-0.5 flex h-[18px] min-w-[18px] shrink-0 items-center justify-center rounded bg-brand-soft text-[11px] font-semibold text-brand">
                    {qi + 1}
                  </span>
                  <div className="flex-1 text-[13.5px] leading-relaxed text-ink">
                    {q.stem}
                    {q.type === 'short' && (
                      <span className="ml-1.5 rounded bg-slate-100 px-1 py-0.5 text-[10.5px] text-slate-500">
                        简答
                      </span>
                    )}
                  </div>
                </div>

                {q.type === 'single' && (
                  <div className="ml-[26px] space-y-1">
                    {(q.options ?? []).map((opt, oi) => {
                      const letter = LETTERS[oi]
                      const isChosen = chosen === letter
                      const isExpected = res && res.expected === letter
                      let tone = 'border-slate-200 hover:border-brand/40 hover:bg-brand-soft/40'
                      if (isChosen && !res) tone = 'border-brand bg-brand-soft'
                      if (res) {
                        if (isExpected) tone = 'border-emerald-300 bg-emerald-50'
                        else if (isChosen) tone = 'border-red-300 bg-red-50'
                        else tone = 'border-slate-200 opacity-70'
                      }
                      return (
                        <label
                          key={letter}
                          className={`flex cursor-pointer items-start gap-2 rounded-lg border px-2.5 py-1.5 text-[13px] leading-snug transition ${tone} ${
                            res ? 'cursor-default' : ''
                          }`}
                        >
                          <input
                            type="radio"
                            name={`${quiz.id}-${q.id}`}
                            checked={isChosen}
                            disabled={!!res}
                            onChange={() => setAnswer(q.id, letter)}
                            className="mt-0.5 h-3.5 w-3.5 shrink-0 accent-indigo-600"
                          />
                          <span className="min-w-0 flex-1 text-slate-700">{opt}</span>
                          {res && isExpected && <span className="shrink-0 text-[11px] text-emerald-600">✓</span>}
                          {res && isChosen && !isExpected && (
                            <span className="shrink-0 text-[11px] text-red-500">✗</span>
                          )}
                        </label>
                      )
                    })}
                  </div>
                )}

                {q.type === 'short' && (
                  <div className="ml-[26px]">
                    <textarea
                      value={chosen}
                      disabled={!!res}
                      onChange={(e) => setAnswer(q.id, e.target.value)}
                      rows={2}
                      placeholder="用一两句话写下你的理解…"
                      className="w-full resize-y rounded-lg border border-slate-200 px-2.5 py-1.5 text-[13px] leading-relaxed outline-none transition placeholder:text-slate-400 focus:border-brand/50 disabled:bg-slate-50"
                    />
                  </div>
                )}

                {res && (
                  <div className="ml-[26px] mt-1.5 rounded-lg bg-slate-50 px-2.5 py-2 text-[12px] leading-relaxed">
                    <div className={res.correct ? 'text-emerald-600' : 'text-amber-600'}>
                      {res.correct ? '✓ ' : '✗ '}
                      {res.feedback}
                    </div>
                    {!res.correct && (
                      <div className="mt-1 text-slate-600">
                        <span className="font-medium">参考答案：</span>
                        {res.expected}
                      </div>
                    )}
                    {res.explanation && (
                      <div className="mt-1 text-slate-500">
                        <span className="font-medium">解析：</span>
                        {res.explanation}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )
          })}

          <div className="flex items-center justify-between gap-2 border-t border-slate-100 pt-3">
            <div className="text-[11.5px] text-slate-400">
              {graded
                ? '错题已记录到学习画像'
                : `已作答 ${answeredCount}/${questions.length}`}
            </div>
            {graded ? (
              <button
                onClick={retry}
                className="rounded-lg border border-slate-200 px-3 py-1.5 text-[12.5px] font-medium text-slate-600 transition hover:border-brand/40 hover:text-brand"
              >
                再做一次
              </button>
            ) : (
              <button
                onClick={() => void submit()}
                disabled={!allAnswered || submitting || !sessionId}
                className="rounded-lg bg-brand px-3.5 py-1.5 text-[12.5px] font-medium text-white transition hover:bg-indigo-600 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-400"
              >
                {submitting ? '判分中…' : '提交作答'}
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
