/**
 * 练习题卡片：可作答 → 提交判分 → 显示解析与薄弱点反馈。
 *
 * 单选题点选项即选中，简答题填文本；全部作答后可提交，
 * 判分结果由后端返回（客观题本地判定，简答题走模型评审）。
 */
import { useMemo, useState } from 'react';
import { quizApi, type QuizPayload, type QuizResultItem } from '../services/quizApi';
import { fmtTime } from '../services/aiApi';
import { AlertIcon, CheckIcon, SendIcon, SparkIcon } from '../shared/icons';

interface Props {
  quiz: QuizPayload;
  /** 当前会话 id（判分要落库到会话上） */
  sessionId?: string | null;
  /** 点击引用跳转视频位置 */
  onSeek?: (seconds: number) => void;
}

export default function QuizCard({ quiz, sessionId, onSeek }: Props) {
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [results, setResults] = useState<QuizResultItem[] | null>(null);
  const [score, setScore] = useState<{ correct: number; total: number; percent: number } | null>(null);
  const [weakPoints, setWeakPoints] = useState<string>('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const answered = useMemo(
    () => quiz.questions.filter((q) => (answers[q.id] || '').trim()).length,
    [quiz.questions, answers],
  );
  const allAnswered = answered === quiz.questions.length;

  const resultOf = (id: string) => results?.find((r) => r.id === id);

  const pick = (qid: string, value: string) => {
    if (results) return; // 已判分后锁定答案
    setAnswers((prev) => ({ ...prev, [qid]: value }));
  };

  const submit = async () => {
    if (!allAnswered || submitting) return;
    setSubmitting(true);
    setError('');
    try {
      const res = await quizApi.submit({
        sessionId: sessionId || '',
        quiz,
        answers
      });
      setResults(res.results);
      setScore({ correct: res.correct, total: res.total, percent: res.score });
      setWeakPoints(res.profile?.['薄弱点'] || '');
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSubmitting(false);
    }
  };

  const retry = () => {
    setAnswers({});
    setResults(null);
    setScore(null);
    setWeakPoints('');
    setError('');
  };

  return (
    <div className="overflow-hidden rounded-2xl border border-accent/30 bg-card shadow-sm">
      {/* 卡片头 */}
      <div className="flex items-center gap-2 border-b border-border bg-accent-soft px-4 py-2.5">
        <SparkIcon className="h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
        <span className="text-sm font-semibold text-foreground">练习题</span>
        <span className="text-xs text-muted-foreground">
          {quiz.chapter || '全课程'} · {quiz.difficulty || '中等'} · {quiz.questions.length} 题
        </span>
        {score && (
          <span className="ml-auto text-sm font-semibold text-accent">
            {score.correct}/{score.total}（{score.percent}%）
          </span>
        )}
      </div>

      {/* 题目 */}
      <div className="space-y-4 p-4">
        {quiz.questions.map((q, qi) => {
          const res = resultOf(q.id);
          return (
            <div key={q.id} className="space-y-2">
              <div className="flex items-start gap-2">
                <span className="mt-0.5 shrink-0 rounded bg-muted px-1.5 py-0.5 text-[11px] font-medium tabular-nums text-muted-foreground">
                  {qi + 1}
                </span>
                <p className="min-w-0 flex-1 text-sm leading-relaxed text-foreground">{q.stem}</p>
                {res && (
                  <span
                    className={`shrink-0 rounded px-1.5 py-0.5 text-[11px] font-medium ${
                      res.correct ? 'bg-success-soft text-success' : 'bg-destructive/10 text-destructive'
                    }`}
                  >
                    {res.correct ? '答对' : '答错'}
                  </span>
                )}
              </div>

              {q.type === 'single' ? (
                <div className="ml-6 space-y-1.5">
                  {q.options.map((opt, oi) => {
                    // 字母按选项序号取，不能取文本首字符 ——
                    // 后端已剥掉 'A. ' 这类前缀，文本首字是中文（会误显示成「系 系统…」）
                    const letter = 'ABCDEFGH'[oi] || String(oi + 1);
                    const chosen = answers[q.id] === letter;
                    const isAnswer = (q.answer || '').toUpperCase().startsWith(letter);
                    return (
                      <button
                        key={`${q.id}-${oi}`}
                        type="button"
                        disabled={!!results}
                        onClick={() => pick(q.id, letter)}
                        className={`flex w-full items-start gap-2 rounded-lg border px-3 py-2 text-left text-xs transition-colors duration-fast ease-out disabled:cursor-default ${
                          results
                            ? isAnswer
                              ? 'border-success/50 bg-success-soft text-foreground'
                              : chosen
                                ? 'border-destructive/50 bg-destructive/5 text-foreground'
                                : 'border-border text-muted-foreground'
                            : chosen
                              ? 'border-accent bg-accent-soft text-foreground'
                              : 'border-border text-muted-foreground hover:border-accent hover:bg-muted/50'
                        }`}
                      >
                        <span className="shrink-0 font-medium">{letter}</span>
                        <span className="min-w-0 flex-1">{opt}</span>
                        {results && isAnswer && (
                          <CheckIcon className="h-3.5 w-3.5 shrink-0 text-success" aria-hidden="true" />
                        )}
                      </button>
                    );
                  })}
                </div>
              ) : (
                <div className="ml-6">
                  <textarea
                    value={answers[q.id] || ''}
                    disabled={!!results}
                    onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                    rows={2}
                    placeholder="写下你的理解…"
                    className="w-full resize-none rounded-lg border border-border bg-card px-3 py-2 text-xs leading-relaxed text-foreground transition-colors duration-fast ease-out placeholder:text-muted-foreground/70 focus:border-accent focus:outline-none focus:ring-2 focus:ring-ring/30 disabled:opacity-80"
                  />
                </div>
              )}

              {res && (
                <div className="ml-6 space-y-1 rounded-lg bg-muted/60 px-3 py-2">
                  {!res.correct && q.type === 'single' && (
                    <p className="text-[11px] leading-relaxed text-foreground">
                      <span className="font-medium">正确答案：</span>
                      {res.expected}
                    </p>
                  )}
                  {res.feedback && (
                    <p className="text-[11px] leading-relaxed text-muted-foreground">
                      <span className="font-medium text-foreground">评语：</span>
                      {res.feedback}
                    </p>
                  )}
                  {res.explanation && (
                    <p className="text-[11px] leading-relaxed text-muted-foreground">
                      <span className="font-medium text-foreground">解析：</span>
                      {res.explanation}
                    </p>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* 引用来源 */}
      {quiz.citations && quiz.citations.length > 0 && (
        <div className="border-t border-border px-4 py-2.5">
          <p className="mb-1.5 text-[11px] font-medium text-muted-foreground">题目依据</p>
          <div className="flex flex-wrap gap-1.5">
            {quiz.citations.map((c) => (
              <button
                key={`${c.course_id}-${c.node_index}-${c.idx}`}
                type="button"
                onClick={() => onSeek?.(c.start)}
                title={c.snippet || c.title}
                className="rounded border border-border bg-card px-2 py-0.5 text-[11px] text-accent transition-colors duration-fast ease-out hover:border-accent hover:bg-accent-soft"
              >
                [{c.idx}] {fmtTime(c.start)} {String(c.title || '').slice(0, 14)}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* 操作区 */}
      <div className="flex items-center gap-2 border-t border-border px-4 py-3">
        {error && (
          <span className="flex min-w-0 flex-1 items-start gap-1.5 text-[11px] leading-relaxed text-destructive">
            <AlertIcon className="mt-0.5 h-3 w-3 shrink-0" aria-hidden="true" />
            {error}
          </span>
        )}
        {!results && (
          <span className="min-w-0 flex-1 text-[11px] text-muted-foreground">
            已作答 {answered}/{quiz.questions.length}
            {allAnswered ? '，可以提交了' : '，全部作答后可提交'}
          </span>
        )}
        {results && weakPoints && (
          <span className="min-w-0 flex-1 truncate text-[11px] text-warning">
            薄弱点已更新：{weakPoints.slice(0, 40)}
          </span>
        )}
        {results ? (
          <button
            type="button"
            onClick={retry}
            className="shrink-0 rounded-lg border border-border px-3 py-1.5 text-xs font-medium text-muted-foreground transition-colors duration-fast ease-out hover:border-accent hover:text-accent"
          >
            再练一次
          </button>
        ) : (
          <button
            type="button"
            onClick={() => void submit()}
            disabled={!allAnswered || submitting}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-accent px-3.5 py-1.5 text-xs font-medium text-accent-foreground transition-colors duration-fast ease-out hover:bg-accent-hover disabled:opacity-40"
          >
            <SendIcon className="h-3.5 w-3.5" aria-hidden="true" />
            {submitting ? '判分中…' : '提交答案'}
          </button>
        )}
      </div>
    </div>
  );
}
