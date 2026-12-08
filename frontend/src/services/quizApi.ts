/**
 * 练习题接口封装。
 *
 * 出题由智能体工具 generate_quiz 触发（SSE quiz 事件），
 * 作答后调用 /api/quiz/submit 由后端判分并回写学习画像。
 */

export interface QuizQuestion {
  id: string;
  /** single = 单选，short = 简答 */
  type: 'single' | 'short';
  stem: string;
  options: string[];
  answer: string;
  explanation: string;
  reference: number[];
}

export interface QuizCitation {
  idx: number;
  course_id?: string;
  course_title?: string;
  node_index: number;
  title: string;
  start: number;
  end: number;
  snippet?: string;
}

export interface QuizPayload {
  chapter: string;
  difficulty: string;
  topic?: string;
  questions: QuizQuestion[];
  citations?: QuizCitation[];
}

export interface QuizResultItem {
  id: string;
  correct: boolean;
  feedback: string;
  expected: string;
  explanation: string;
}

export interface QuizSubmitResult {
  quiz_id: string;
  score: number;
  correct: number;
  total: number;
  results: QuizResultItem[];
  profile?: Record<string, string>;
}

const BASE = '/api/ai/quiz';

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  let resp: Response;
  try {
    resp = await fetch(`${BASE}${path}`, init);
  } catch {
    throw new Error('AI 服务未启动，请确认后端(8081)正在运行');
  }
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const body = (await resp.json()) as { detail?: string; error?: string };
      detail = body.detail || body.error || detail;
    } catch {
      /* 非 JSON 响应 */
    }
    throw new Error(detail);
  }
  return resp.json() as Promise<T>;
}

export const quizApi = {
  /** 提交作答，返回逐题对错、反馈与解析 */
  submit: (payload: {
    sessionId: string;
    quiz: QuizPayload;
    answers: Record<string, string>;
  }) =>
    req<QuizSubmitResult>('/submit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: payload.sessionId,
        quiz: payload.quiz,
        answers: payload.answers
      })
    }),

  /** 练习统计（各章节正确率） */
  stats: () =>
    req<{
      attempts: number;
      avg_score: number;
      by_chapter: { chapter: string; accuracy: number; attempts: number }[];
    }>('/stats')
};
