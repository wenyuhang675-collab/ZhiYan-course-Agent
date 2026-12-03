/**
 * 知识服务（知言 Agent）前端接口封装。
 *
 * 走 Vite 的 /api 代理到 Spring Boot(8081)，再由它转发给 Python 知识服务(8000)。
 * 后端 Jackson 配置了 SNAKE_CASE，所以字段统一按 snake_case 处理。
 */

export interface VideoNodeBrief {
  index: number;
  start: number;
  end: number;
  duration: number;
  title: string;
  key_point_count: number;
  merged_count: number;
  ocr_confidence: number;
  /**
   * 图示关系（多模态解析产出，OCR 拿不到）。
   * 例如「中心蓝色框'进程控制块'引出四条分支…」
   * 可能为空字符串。
   */
  visual_relations?: string;
}

export interface NodeDetail {
  index: number;
  title: string;
  start: number;
  end: number;
  range: string;
  summary: string;
  key_points: string[];
}

export interface Citation {
  idx: number;
  course_id?: string;
  course_title?: string;
  node_index: number;
  title: string;
  start: number;
  end: number;
  score: number;
  snippet: string;
}

export interface StudyNote {
  id: string;
  course_id: string;
  node_index: number | null;
  anchor_seconds: number | null;
  title: string;
  content: string;
  source: string;
  source_label: string;
  created_at: number;
}

export interface ToolCall {
  id: string;
  name: string;
  args?: Record<string, unknown>;
  ok?: boolean;
  preview?: string;
  latency_ms?: number;
}

/** 后端 SSE 事件 */
export type SseEvent =
  | { event: 'meta'; data: Record<string, unknown> }
  | { event: 'node_context'; data: NodeDetail }
  | { event: 'thinking'; data: { text: string } }
  | { event: 'tool_call'; data: ToolCall }
  | { event: 'tool_result'; data: ToolCall }
  | { event: 'citations'; data: Citation[] }
  | { event: 'token'; data: { text: string } }
  | { event: 'done'; data: { message_id: string; content: string } }
  | { event: 'error'; data: { code: string; message: string } };

const BASE = '/api/ai';

export function fmtTime(sec: number): string {
  const s = Math.max(0, Math.floor(sec || 0));
  const m = Math.floor(s / 60);
  return `${String(m).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let resp: Response;
  try {
    resp = await fetch(`${BASE}${path}`, init);
  } catch {
    throw new Error('AI 服务未启动，请确认后端(8081)正在运行');
  }
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const body = (await resp.json()) as { message?: string; error?: string; detail?: string };
      detail = body.message || body.error || body.detail || detail;
    } catch {
      /* 非 JSON 响应 */
    }
    throw new Error(detail);
  }
  return (await resp.json()) as T;
}

export const aiApi = {
  health: () => request<{ zhiyan: string; base_url: string; mapped_courses: number }>('/health'),

  getNodes: (courseId: string) =>
    request<{ nodes: VideoNodeBrief[]; mapped?: boolean; duration?: number; title?: string }>(
      `/courses/${encodeURIComponent(courseId)}/nodes`
    ),

  nodeAt: (courseId: string, seconds: number) =>
    request<{ seconds: number; node: NodeDetail | null }>(
      // 不在这里取整：边界值（如 520.97）取整后会落到上一个节点，
      // 由调用方决定传什么精度。
      `/courses/${encodeURIComponent(courseId)}/node-at?seconds=${seconds}`
    ),

  listNotes: (courseId: string, keyword = '') =>
    request<{ total: number; notes: StudyNote[] }>(
      `/notes?course_id=${encodeURIComponent(courseId)}&keyword=${encodeURIComponent(keyword)}&limit=200`
    ),

  createNote: (payload: {
    courseId: string;
    content: string;
    title?: string;
    nodeIndex?: number;
    anchorSeconds?: number;
    source?: string;
  }) =>
    request<StudyNote>('/notes', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        course_id: payload.courseId,
        content: payload.content,
        title: payload.title,
        node_index: payload.nodeIndex,
        anchor_seconds: payload.anchorSeconds,
        source: payload.source ?? 'MANUAL'
      })
    }),

  deleteNote: (noteId: string) =>
    request<{ deleted: string }>(`/notes/${encodeURIComponent(noteId)}`, { method: 'DELETE' })
};

/** 平台课程（总智能体视角） */
export interface PlatformCourse {
  id: string;
  title: string;
  category: string;
  note: string;
  duration: number;
  node_count: number;
}

export interface RouteResult {
  question: string;
  target: "course" | "summary";
  source: "keyword" | "llm" | "default";
  hint: string;
}

export const summaryApi = {
  /** 平台所有已解析课程 + 统计 */
  courses: () =>
    request<{
      courses: PlatformCourse[];
      stats: { courses: number; nodes: number; covered_seconds: number };
      vector: { collection: string; count: number };
    }>("/summary/courses"),

  /** 意图路由（判断问题该给哪个智能体） */
  route: (message: string) =>
    request<RouteResult>("/summary/route", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message })
    })
};

/** 总智能体对话（跨课程，无 seconds） */
export function streamSummaryChat(
  payload: { message: string; sessionId?: string },
  handlers: StreamHandlers
): () => void {
  const controller = new AbortController();

  void (async () => {
    try {
      const resp = await fetch(`${BASE}/summary/chat/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: payload.message,
          session_id: payload.sessionId
        }),
        signal: controller.signal
      });

      if (!resp.ok || !resp.body) {
        handlers.onError(`AI 服务返回 HTTP ${resp.status}`);
        handlers.onFinish();
        return;
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";

      const dispatch = (block: string) => {
        const lines = block.split("\n");
        let eventName = "message";
        const dataLines: string[] = [];
        for (const line of lines) {
          if (line.startsWith("event:")) eventName = line.slice(6).trim();
          else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
        }
        if (!dataLines.length) return;
        try {
          const parsed = JSON.parse(dataLines.join("\n")) as unknown;
          handlers.onEvent({ event: eventName, data: parsed } as SseEvent);
        } catch {
          /* 忽略解析失败的分块 */
        }
      };

      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let sep = buffer.indexOf("\n\n");
        while (sep !== -1) {
          const block = buffer.slice(0, sep);
          buffer = buffer.slice(sep + 2);
          if (block.trim()) dispatch(block);
          sep = buffer.indexOf("\n\n");
        }
      }
      if (buffer.trim()) dispatch(buffer);
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        handlers.onError((err as Error).message || "对话失败");
      }
    } finally {
      handlers.onFinish();
    }
  })();

  return () => controller.abort();
}

export interface StreamHandlers {
  onEvent: (evt: SseEvent) => void;
  onError: (message: string) => void;
  onFinish: () => void;
}

/**
 * 发起旁听对话，按 SSE 解析事件。
 * 返回 abort 函数用于「停止生成」。
 */
export function streamChat(
  courseId: string,
  payload: { message: string; seconds: number; sessionId?: string },
  handlers: StreamHandlers
): () => void {
  const controller = new AbortController();

  void (async () => {
    try {
      const resp = await fetch(`${BASE}/courses/${encodeURIComponent(courseId)}/chat/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: payload.message,
          seconds: payload.seconds,
          session_id: payload.sessionId
        }),
        signal: controller.signal
      });

      if (!resp.ok || !resp.body) {
        handlers.onError(`AI 服务返回 HTTP ${resp.status}`);
        handlers.onFinish();
        return;
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      const dispatch = (block: string) => {
        const lines = block.split('\n');
        let eventName = 'message';
        const dataLines: string[] = [];
        for (const line of lines) {
          if (line.startsWith('event:')) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith('data:')) {
            dataLines.push(line.slice(5).trim());
          }
        }
        if (!dataLines.length) return;
        try {
          const parsed = JSON.parse(dataLines.join('\n')) as unknown;
          handlers.onEvent({ event: eventName, data: parsed } as SseEvent);
        } catch {
          /* 忽略解析失败的分块 */
        }
      };

      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let sep = buffer.indexOf('\n\n');
        while (sep !== -1) {
          const block = buffer.slice(0, sep);
          buffer = buffer.slice(sep + 2);
          if (block.trim()) dispatch(block);
          sep = buffer.indexOf('\n\n');
        }
      }
      if (buffer.trim()) dispatch(buffer);
    } catch (err) {
      if ((err as Error).name === 'AbortError') {
        // 用户主动停止
      } else {
        handlers.onError((err as Error).message || '对话失败');
      }
    } finally {
      handlers.onFinish();
    }
  })();

  return () => controller.abort();
}
