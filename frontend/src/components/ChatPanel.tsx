/**
 * 统一对话面板。
 *
 * 两个入口共用：
 *  - mode="summary"：跨课程助手（AssistantPage）
 *  - mode="course" ：播放页旁听助手（CourseAIAssistant），额外接收 seconds / onSeek
 *
 * 状态全部来自 ChatRuntime（会话持久化 + SSE 适配 + 重试兜底），
 * 本组件只负责渲染与交互。
 */
import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import AssistantMarkdown from './AssistantMarkdown';
import QuizCard from './QuizCard';
import { ChatRuntime, type ChatMessage } from '../chat/runtime';
import { sessionKey } from '../services/chatSessionApi';
import { fmtTime } from '../services/aiApi';
import {
  AlertIcon,
  CheckIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  NoteIcon,
  SendIcon,
  SparkIcon,
  StopIcon
} from '../shared/icons';

interface Props {
  mode: 'summary' | 'course';
  courseId?: string;
  /** 播放位置，仅 mode="course" 用 */
  seconds?: number;
  /** 引用角标点击跳转，仅 mode="course" 用 */
  onSeek?: (seconds: number) => void;
  /** 存为笔记回调，未传则不显示该按钮 */
  onSaveNote?: (content: string) => void;
  /** 顶栏右侧额外插槽（如课程助手的「笔记 N」按钮） */
  headerExtra?: React.ReactNode;
  className?: string;
  /** 平台课程名，用于生成更贴合的空态建议（跨课程模式） */
  suggestionsFromCourses?: string[];
}

const SUGGESTIONS: Record<'summary' | 'course', string[]> = {
  summary: ['平台上有哪些课程？', '哪门课讲过 PV 操作？', '我的笔记里记过什么？', '我学到哪了？'],
  course: ['这一节讲的什么？', '帮我总结当前知识点', '把一个关键概念解释得再简单些']
};

export default function ChatPanel({
  mode,
  courseId,
  seconds = 0,
  onSeek,
  onSaveNote,
  headerExtra,
  className = '',
  suggestionsFromCourses
}: Props) {
  const [banner, setBanner] = useState('');
  const [input, setInput] = useState('');
  const [showSessions, setShowSessions] = useState(false);

  // runtime 只依赖真正影响端点的参数；seconds 通过 ref 传给 buildPayload，
  // 避免播放进度每秒变化时重建 runtime 把整段对话清空。
  const secondsRef = useRef(seconds);
  secondsRef.current = seconds;

  const runtime = useMemo(
    () =>
      new ChatRuntime({
        mode,
        courseId,
        sessionKey: sessionKey(mode, courseId || 'all'),
        endpoint: (sid) =>
          mode === 'summary'
            ? '/api/ai/summary/chat/stream'
            : `/api/ai/courses/${encodeURIComponent(courseId || '')}/chat/stream`,
        buildPayload: (message, sid) =>
          mode === 'summary'
            ? { message, session_id: sid }
            : { message, session_id: sid, seconds: secondsRef.current || 0 },
        onSessionId: () => {},
        onFallback: (info) => setBanner(`${info.message}（${info.from} → ${info.to}）`),
        onErrorBanner: (msg) => setBanner(msg)
      }),
    [mode, courseId]
  );

  const snapshot = useSyncExternalStore(runtime.subscribe, runtime.getSnapshot, runtime.getSnapshot);

  const listRef = useRef<HTMLDivElement | null>(null);
  // 用户向上翻阅历史时不打扰；只有贴近底部才自动跟随
  const stickToBottomRef = useRef(true);

  useEffect(() => {
    void runtime.init();
  }, [runtime]);

  useEffect(() => {
    if (!stickToBottomRef.current) return;
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: 'smooth' });
    // 依赖 snapshot.version：流式 token 追加时 messages.length 不变，
    // 只靠长度会导致长回答滚动跟不上，内容「看不见」。
  }, [snapshot.version]);

  const busy = runtime.messages.some((m) => m.status?.type === 'running');

  // 用真实课程名生成建议，比写死的通用问句更有指向性；
  // 课程太少时退回默认建议，避免一屏只有两个按钮。
  const suggestions = useMemo(() => {
    const names = (suggestionsFromCourses ?? []).filter(Boolean);
    if (mode !== 'summary' || names.length < 2) return undefined;
    const pick = names.slice(0, 2);
    return [
      `《${pick[0]}》主要讲了什么？`,
      `《${pick[1]}》的重点是什么？`,
      '哪门课讲过 PV 操作？在第几分钟？',
      '我的笔记里记过什么？'
    ];
  }, [mode, suggestionsFromCourses]);

  const send = (text: string) => {
    const content = text.trim();
    if (!content) return;
    setInput('');
    void runtime.send(content);
  };

  return (
    <div
      className={`flex h-full min-h-0 flex-col overflow-hidden rounded-2xl border border-border bg-card shadow-sm ${className}`}
    >
      {/* 顶栏 */}
      <div className="flex items-center justify-between gap-2 border-b border-border px-4 py-3">
        <div className="flex min-w-0 items-center gap-2">
          <SparkIcon className="h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
          <h2 className="truncate text-sm font-semibold text-foreground">
            {mode === 'summary' ? '知言 · 跨课程助手' : '课程 AI 助手'}
          </h2>
          {busy && (
            <span className="flex shrink-0 items-center gap-1.5 text-xs text-accent" role="status">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-accent" />
              生成中…
            </span>
          )}
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          {headerExtra}
          <button
            type="button"
            onClick={() => {
              setShowSessions((v) => !v);
              if (!showSessions) void runtime.refreshSessions();
            }}
            aria-pressed={showSessions}
            className="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs font-medium text-muted-foreground transition-colors duration-fast ease-out hover:border-accent hover:text-accent"
          >
            会话 {runtime.sessions.length}
          </button>
          <button
            type="button"
            onClick={() => void runtime.newSession()}
            className="rounded-md border border-border px-2.5 py-1 text-xs font-medium text-muted-foreground transition-colors duration-fast ease-out hover:border-accent hover:text-accent"
          >
            + 新对话
          </button>
        </div>
      </div>

      {/* 会话列表抽屉 */}
      {showSessions && (
        <div className="max-h-44 overflow-y-auto border-b border-border bg-muted/40 px-3 py-2">
          {runtime.sessions.length === 0 && (
            <p className="py-2 text-center text-xs text-muted-foreground">暂无会话</p>
          )}
          {runtime.sessions.map((s) => (
            <div
              key={s.id}
              className="flex items-center gap-2 rounded-md px-2 py-1.5 text-xs hover:bg-card"
            >
              <button
                type="button"
                onClick={() => void runtime.switchSession(s.id)}
                className={`min-w-0 flex-1 truncate text-left transition-colors duration-fast ease-out hover:text-accent ${
                  s.id === runtime.sessionId ? 'font-semibold text-accent' : 'text-foreground'
                }`}
              >
                {s.title}
              </button>
              <span className="shrink-0 text-[10px] tabular-nums text-muted-foreground">
                {s.message_count} 条
              </span>
              <button
                type="button"
                onClick={() => void runtime.deleteSession(s.id)}
                aria-label={`删除会话「${s.title}」`}
                className="shrink-0 rounded px-1 text-muted-foreground transition-colors duration-fast ease-out hover:text-destructive"
              >
                ×
              </button>
            </div>
          ))}
        </div>
      )}

      {/* 错误 / 降级提示条 */}
      {banner && (
        <div className="flex items-start gap-2 border-b border-warning/30 bg-warning-soft px-4 py-2 text-xs leading-relaxed text-warning">
          <AlertIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span className="min-w-0 flex-1">{banner}</span>
          <button
            type="button"
            onClick={() => setBanner('')}
            aria-label="关闭提示"
            className="shrink-0 rounded px-1 transition-opacity hover:opacity-70"
          >
            ×
          </button>
        </div>
      )}

      {/* 消息区 */}
      <div
        ref={listRef}
        onScroll={(e) => {
          const el = e.currentTarget;
          // 距底部 80px 内视为「贴底」，此时才自动跟随新内容
          stickToBottomRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
        }}
        className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4"
      >
        {runtime.messages.length === 0 && (
          <div className="mx-auto max-w-2xl px-2 py-8">
            <div className="flex items-center gap-2">
              <SparkIcon className="h-5 w-5 text-accent" aria-hidden="true" />
              <h3 className="text-base font-semibold text-foreground">
                {mode === 'summary' ? '有什么想学的？' : '边看边问'}
              </h3>
            </div>
            <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">
              {mode === 'summary'
                ? '我可以跨课程找知识点、翻你的笔记、看学习进度。'
                : '你在视频里看到哪，我就知道哪 —— 问「这里讲的什么」都行。'}
            </p>
            <div className="mt-4 grid gap-2 lg:grid-cols-2">
              {(suggestions ?? SUGGESTIONS[mode]).map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => send(q)}
                  className="group flex items-start justify-between gap-2 rounded-xl border border-border bg-card px-3.5 py-2.5 text-left text-xs leading-relaxed text-muted-foreground transition-all duration-fast ease-out hover:-translate-y-0.5 hover:border-accent hover:text-accent hover:shadow-sm"
                >
                  <span className="min-w-0 flex-1">{q}</span>
                  <ChevronRightIcon
                    className="mt-0.5 h-3.5 w-3.5 shrink-0 transition-transform duration-fast group-hover:translate-x-0.5"
                    aria-hidden="true"
                  />
                </button>
              ))}
            </div>
          </div>
        )}

        {runtime.messages.map((m) => (
          <MessageRow
            key={m.id}
            msg={m}
            sessionId={runtime.sessionId}
            onRetry={() => runtime.retry(m.id)}
            onSeek={onSeek}
            onSaveNote={onSaveNote}
          />
        ))}
      </div>

      {/* 输入区 */}
      <div className="border-t border-border p-3">
        <div className="flex items-end gap-2">
          <label htmlFor={`chat-input-${mode}`} className="sr-only">
            输入消息
          </label>
          <textarea
            id={`chat-input-${mode}`}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                send(input);
              }
            }}
            rows={1}
            placeholder="问点什么…（Enter 发送，Shift+Enter 换行）"
            className="max-h-28 min-h-[44px] flex-1 resize-none rounded-xl border border-border bg-card px-3.5 py-2.5 text-sm text-foreground transition-colors duration-fast ease-out placeholder:text-muted-foreground/70 focus:border-accent focus:outline-none focus:ring-2 focus:ring-ring/30"
          />
          {busy ? (
            <button
              type="button"
              onClick={() => runtime.stop()}
              className="inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-xl bg-primary px-4 text-sm font-medium text-primary-foreground transition-opacity duration-fast ease-out hover:opacity-90"
            >
              <StopIcon className="h-4 w-4" aria-hidden="true" />
              停止
            </button>
          ) : (
            <button
              type="button"
              onClick={() => send(input)}
              disabled={!input.trim()}
              className="inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-xl bg-accent px-4 text-sm font-medium text-accent-foreground transition-colors duration-fast ease-out hover:bg-accent-hover disabled:opacity-40"
            >
              <SendIcon className="h-4 w-4" aria-hidden="true" />
              发送
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ 单条消息 */

function MessageRow({
  msg,
  sessionId,
  onRetry,
  onSeek,
  onSaveNote
}: {
  msg: ChatMessage;
  sessionId?: string | null;
  onRetry: () => void;
  onSeek?: (seconds: number) => void;
  onSaveNote?: (content: string) => void;
}) {
  const [openThinking, setOpenThinking] = useState(false);
  const [saved, setSaved] = useState(false);

  const texts = msg.parts.filter((p) => p.type === 'text').map((p) => p.text || '').join('');
  const reasoning = msg.parts.filter((p) => p.type === 'reasoning').map((p) => p.text || '').join('');
  const tools = msg.parts.filter((p) => p.type === 'tool').map((p) => p.tool);
  const citations = msg.parts.filter((p) => p.type === 'citation').map((p) => p.citation);
  const quizzes = msg.parts.filter((p) => p.type === 'quiz' && p.quiz).map((p) => p.quiz!);

  if (msg.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] break-words rounded-2xl rounded-br-sm bg-accent px-4 py-2.5 shadow-sm">
          <AssistantMarkdown content={texts} tone="user" />
        </div>
      </div>
    );
  }

  const failed = msg.status?.type === 'error' || msg.status?.type === 'incomplete';

  return (
    <div className="space-y-2">
      {tools.map((t, i) => (
        <ToolCard key={i} tool={t} />
      ))}

      {quizzes.map((q, i) => (
        <QuizCard key={i} quiz={q} sessionId={sessionId} onSeek={onSeek} />
      ))}

      {reasoning && (
        <div>
          <button
            type="button"
            onClick={() => setOpenThinking((v) => !v)}
            aria-expanded={openThinking}
            className="inline-flex items-center gap-1 text-[11px] text-muted-foreground transition-colors duration-fast ease-out hover:text-accent"
          >
            {openThinking ? (
              <ChevronDownIcon className="h-3 w-3" aria-hidden="true" />
            ) : (
              <ChevronRightIcon className="h-3 w-3" aria-hidden="true" />
            )}
            {msg.status?.type === 'running' ? '思考中…' : '查看思考过程'}
          </button>
          {openThinking && (
            <div className="mt-1 max-h-36 overflow-y-auto whitespace-pre-wrap rounded-lg bg-muted px-3 py-2 text-[11px] leading-relaxed text-muted-foreground">
              {reasoning}
            </div>
          )}
        </div>
      )}

      {failed ? (
        <div className="flex items-start gap-2 rounded-xl border border-destructive/30 bg-destructive/5 px-3 py-2 text-xs leading-relaxed text-destructive">
          <AlertIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span className="min-w-0 flex-1">{msg.error || '发生错误'}</span>
          <button
            type="button"
            onClick={onRetry}
            className="shrink-0 rounded border border-destructive/40 px-2 py-0.5 font-medium transition-colors duration-fast ease-out hover:bg-destructive/10"
          >
            重试
          </button>
        </div>
      ) : (
        <div className="max-w-[92%] break-words rounded-2xl rounded-bl-sm bg-muted px-4 py-2.5">
          <AssistantMarkdown content={texts} streaming={msg.status?.type === 'running'} />
        </div>
      )}

      {citations.length > 0 && (
        <div className="flex flex-wrap gap-1.5 pl-1">
          {citations.map((c, i) => (
            <button
              key={i}
              type="button"
              onClick={() => onSeek?.(Number(c?.start || 0))}
              title={String(c?.snippet || '')}
              className="rounded border border-border bg-card px-2 py-0.5 text-[11px] text-accent transition-colors duration-fast ease-out hover:border-accent hover:bg-accent-soft"
            >
              [{String(c?.idx ?? i + 1)}] {c?.start != null ? fmtTime(Number(c.start)) : ''}{' '}
              {String(c?.title || '').slice(0, 12)}
            </button>
          ))}
        </div>
      )}

      {texts && msg.status?.type === 'complete' && onSaveNote && !saved && (
        <button
          type="button"
          onClick={() => {
            onSaveNote(texts);
            setSaved(true);
          }}
          className="inline-flex items-center gap-1 pl-1 text-[11px] text-muted-foreground transition-colors duration-fast ease-out hover:text-accent"
        >
          <NoteIcon className="h-3 w-3" aria-hidden="true" />
          存为笔记
        </button>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ 工具调用卡片 */

/** 工具中文名：直接展示 name 对用户没意义，映射成「它在做什么」。 */
const TOOL_LABELS: Record<string, string> = {
  search_nodes: '检索知识点',
  list_outline: '读取课程大纲',
  save_learning_note: '记录学习笔记',
  get_learning_profile: '读取学习画像',
  list_all_courses: '列出平台课程',
  search_all_courses: '跨课程检索',
  search_my_notes: '检索我的笔记',
  get_my_profile: '读取学习画像',
  get_course_outline: '读取课程大纲'
};

function ToolCard({ tool }: { tool?: Record<string, unknown> }) {
  const [open, setOpen] = useState(false);
  const name = String(tool?.name || '');
  const label = TOOL_LABELS[name] || name || '调用工具';
  const done = tool?.ok !== undefined;
  const failed = tool?.ok === false;
  const query = tool?.args && typeof tool.args === 'object'
    ? String((tool.args as Record<string, unknown>).query ?? '')
    : '';
  const latency = tool?.latency_ms;
  const preview = tool?.preview ? String(tool.preview) : '';

  return (
    <div className="overflow-hidden rounded-xl border border-border bg-muted/30">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="flex w-full items-center gap-2 px-3 py-2 text-left transition-colors duration-fast ease-out hover:bg-muted/60"
      >
        {failed ? (
          <AlertIcon className="h-3.5 w-3.5 shrink-0 text-destructive" aria-hidden="true" />
        ) : done ? (
          <CheckIcon className="h-3.5 w-3.5 shrink-0 text-success" aria-hidden="true" />
        ) : (
          <span className="h-3.5 w-3.5 shrink-0 animate-spin rounded-full border-[1.5px] border-accent border-t-transparent" />
        )}
        <span className="shrink-0 text-xs font-medium text-foreground">{label}</span>
        {query && (
          <span className="min-w-0 flex-1 truncate text-[11px] text-muted-foreground">
            「{query}」
          </span>
        )}
        <span className="ml-auto flex shrink-0 items-center gap-2">
          {typeof latency === 'number' && (
            <span className="text-[10px] tabular-nums text-muted-foreground">{latency}ms</span>
          )}
          {open ? (
            <ChevronDownIcon className="h-3 w-3 text-muted-foreground" aria-hidden="true" />
          ) : (
            <ChevronRightIcon className="h-3 w-3 text-muted-foreground" aria-hidden="true" />
          )}
        </span>
      </button>
      {open && (
        <div className="space-y-1.5 border-t border-border bg-card px-3 py-2">
          {query && (
            <p className="text-[11px] leading-relaxed text-muted-foreground">
              <span className="font-medium text-foreground">检索词：</span>
              {query}
            </p>
          )}
          {preview && (
            <pre className="max-h-40 overflow-auto whitespace-pre-wrap rounded-lg bg-muted/60 px-2.5 py-2 text-[11px] leading-relaxed text-muted-foreground">
              {preview}
            </pre>
          )}
          {!query && !preview && (
            <p className="text-[11px] text-muted-foreground">（无参数与返回内容）</p>
          )}
        </div>
      )}
    </div>
  );
}
