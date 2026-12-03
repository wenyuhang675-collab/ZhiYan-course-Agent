import { useEffect, useRef, useState } from "react";
import AssistantMarkdown from "../components/AssistantMarkdown";
import { Link } from "react-router-dom";
import {
  fmtTime,
  streamSummaryChat,
  summaryApi,
  type Citation,
  type PlatformCourse,
  type ToolCall
} from "../services/aiApi";
import {
  AlertIcon,
  BookIcon,
  CheckIcon,
  ChatIcon,
  ChevronRightIcon,
  SendIcon,
  SparkIcon,
  StopIcon
} from "../shared/icons";
import { Skeleton, Spinner, btnGhost, inputClass } from "../shared/ui";

interface Msg {
  id: string;
  role: "user" | "assistant";
  content: string;
  thinking: string;
  toolCalls: ToolCall[];
  citations: Citation[];
  streaming?: boolean;
  error?: string;
}

const SUGGESTIONS = [
  "平台上有哪些课程？",
  "哪门课讲过 PV 操作？在第几分钟？",
  "我的笔记里记过什么？",
  "我学到哪了？"
];

const TOOL_LABELS: Record<string, string> = {
  list_all_courses: "列出平台课程",
  search_all_courses: "跨课程检索",
  search_my_notes: "检索我的笔记",
  get_my_profile: "读取学习画像",
  get_course_outline: "读取课程大纲"
};

const AssistantPage = () => {
  const [courses, setCourses] = useState<PlatformCourse[]>([]);
  const [coursesLoading, setCoursesLoading] = useState(true);
  const [stats, setStats] = useState<{ courses: number; nodes: number } | null>(null);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [status, setStatus] = useState<"idle" | "thinking" | "streaming">("idle");
  const [serviceError, setServiceError] = useState("");

  const abortRef = useRef<(() => void) | null>(null);
  const sessionRef = useRef<string | null>(null);
  const listRef = useRef<HTMLDivElement | null>(null);

  // 载入平台课程（右侧栏展示「我能回答的范围」）
  useEffect(() => {
    void (async () => {
      try {
        const data = await summaryApi.courses();
        setCourses(data.courses ?? []);
        setStats({ courses: data.stats?.courses ?? 0, nodes: data.stats?.nodes ?? 0 });
        setServiceError("");
      } catch (err) {
        setServiceError((err as Error).message);
      } finally {
        setCoursesLoading(false);
      }
    })();
  }, []);

  // 自动滚底
  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, status]);

  const send = async (text: string) => {
    const content = text.trim();
    if (!content || status !== "idle") return;

    const userMsg: Msg = {
      id: `u-${Date.now()}`,
      role: "user",
      content,
      thinking: "",
      toolCalls: [],
      citations: []
    };
    const asstMsg: Msg = {
      id: `a-${Date.now()}`,
      role: "assistant",
      content: "",
      thinking: "",
      toolCalls: [],
      citations: [],
      streaming: true
    };
    setMessages((prev) => [...prev, userMsg, asstMsg]);
    setStatus("thinking");
    setInput("");
    setServiceError("");

    const patch = (fn: (m: Msg) => Msg) =>
      setMessages((prev) => prev.map((m) => (m.id === asstMsg.id ? fn(m) : m)));

    const abort = streamSummaryChat(
      { message: content, sessionId: sessionRef.current ?? undefined },
      {
        onEvent: (evt) => {
          switch (evt.event) {
            case "meta": {
              const sid = (evt.data as { session_id?: string }).session_id;
              if (sid) sessionRef.current = sid;
              break;
            }
            case "thinking":
              patch((m) => ({ ...m, thinking: m.thinking + evt.data.text }));
              break;
            case "tool_call":
              patch((m) => ({ ...m, toolCalls: [...m.toolCalls, evt.data] }));
              break;
            case "tool_result":
              patch((m) => ({
                ...m,
                toolCalls: m.toolCalls.map((t) =>
                  t.id === evt.data.id
                    ? {
                        ...t,
                        ok: evt.data.ok,
                        preview: evt.data.preview,
                        latency_ms: evt.data.latency_ms
                      }
                    : t
                )
              }));
              break;
            case "citations":
              patch((m) => ({ ...m, citations: evt.data }));
              break;
            case "token":
              setStatus("streaming");
              patch((m) => ({ ...m, content: m.content + evt.data.text }));
              break;
            case "done":
              patch((m) => ({
                ...m,
                streaming: false,
                content: m.content || evt.data.content
              }));
              break;
            case "error":
              patch((m) => ({ ...m, streaming: false, error: evt.data.message }));
              setServiceError(evt.data.message);
              break;
            default:
              break;
          }
        },
        onError: (msg) => {
          setServiceError(msg);
          patch((m) => ({ ...m, streaming: false, error: msg }));
        },
        onFinish: () => {
          setStatus("idle");
          abortRef.current = null;
        }
      }
    );
    abortRef.current = abort;
  };

  const stop = () => {
    abortRef.current?.();
    abortRef.current = null;
    setStatus("idle");
    setMessages((prev) =>
      prev.map((m) =>
        m.streaming ? { ...m, streaming: false, content: m.content || "（已中断）" } : m
      )
    );
  };

  const busy = status !== "idle";
  const isEmpty = messages.length === 0;

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <p className="text-xs font-semibold uppercase tracking-wide text-accent">AI 学习助手</p>
        <h1 className="text-2xl font-semibold text-foreground sm:text-3xl">跨课程提问</h1>
        <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
          能跨课程检索知识点、翻看你的笔记和学习进度。看视频时想问「这一段讲的什么」，
          请到播放页右侧的课程助手提问。
        </p>
      </header>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_300px]">
        {/* 对话区 */}
        <div className="flex h-[calc(100vh-16rem)] min-h-[520px] flex-col overflow-hidden rounded-xl border border-border bg-card">
          <div className="flex items-center justify-between border-b border-border px-4 py-2.5">
            <div className="flex items-center gap-2">
              <ChatIcon className="h-4 w-4 text-accent" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-foreground">知言 · 跨课程助手</h2>
            </div>
            {busy && (
              <span className="flex items-center gap-1.5 text-xs text-accent" role="status">
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-accent" />
                {status === "thinking" ? "思考中…" : "生成中…"}
              </span>
            )}
          </div>

          <div ref={listRef} className="min-h-0 flex-1 space-y-3 overflow-y-auto p-4">
            {isEmpty && (
              <div className="rounded-lg border border-border bg-muted/50 p-4">
                <p className="text-sm leading-relaxed text-foreground">
                  我是这个平台的 AI 学习助手，能横跨所有课程帮你找内容、翻笔记、看进度。
                </p>
                <div className="mt-3 grid gap-2 sm:grid-cols-2">
                  {SUGGESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => void send(q)}
                      className="flex items-center justify-between gap-2 rounded-lg border border-border bg-card px-3 py-2 text-left text-xs text-muted-foreground transition-colors duration-fast ease-out hover:border-accent hover:text-accent"
                    >
                      <span>{q}</span>
                      <ChevronRightIcon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m) => (
              <div key={m.id} className="space-y-1.5">
                {m.role === "user" ? (
                  <div className="flex justify-end">
                    <div className="max-w-[85%] break-words rounded-lg rounded-br-sm bg-accent px-3.5 py-2">
                      <AssistantMarkdown content={m.content} tone="user" />
                    </div>
                  </div>
                ) : (
                  <>
                    {m.toolCalls.map((t) => (
                      <div
                        key={t.id}
                        className="rounded-lg border border-border bg-muted/40 px-2.5 py-1.5 text-[11px] text-muted-foreground"
                      >
                        <span className="mr-1.5 inline-flex items-center gap-1">
                          {t.ok !== undefined ? (
                            <CheckIcon className="h-3 w-3 text-success" aria-hidden="true" />
                          ) : (
                            <Spinner className="h-3 w-3" />
                          )}
                          <span className="font-medium">
                            {TOOL_LABELS[t.name] ?? t.name}
                          </span>
                        </span>
                        {t.latency_ms !== undefined && (
                          <span className="ml-2 tabular-nums">{t.latency_ms}ms</span>
                        )}
                        {t.preview && (
                          <div className="mt-1 max-h-24 overflow-y-auto whitespace-pre-wrap rounded bg-card px-2 py-1 font-mono text-[10.5px]">
                            {t.preview.slice(0, 300)}
                          </div>
                        )}
                      </div>
                    ))}

                    {m.error ? (
                      <div className="flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2 text-xs leading-relaxed text-destructive">
                        <AlertIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        <span>{m.error}</span>
                      </div>
                    ) : (
                      <div className="max-w-[92%] break-words rounded-lg rounded-bl-sm bg-muted px-3.5 py-2.5">
                        <AssistantMarkdown content={m.content} streaming={m.streaming} />
                      </div>
                    )}

                    {m.citations.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pl-1">
                        {m.citations.map((c) => (
                          <Link
                            key={`${c.course_id}-${c.node_index}-${c.idx}`}
                            to="/courses"
                            className="rounded border border-border bg-card px-2 py-0.5 text-[11px] text-accent transition-colors duration-fast ease-out hover:border-accent hover:bg-accent-soft"
                            title={c.snippet}
                          >
                            [{c.idx}] {fmtTime(c.start)}{" "}
                            {(c.course_title || c.course_id || "").slice(0, 14)}
                          </Link>
                        ))}
                      </div>
                    )}
                  </>
                )}
              </div>
            ))}

            {serviceError && (
              <div className="flex items-start gap-2 rounded-lg border border-warning/30 bg-warning-soft px-3 py-2 text-xs leading-relaxed text-warning">
                <AlertIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>{serviceError}</span>
              </div>
            )}
          </div>

          <div className="border-t border-border p-3">
            <div className="flex items-end gap-2">
              <label htmlFor="summary-assistant-input" className="sr-only">
                向跨课程助手提问
              </label>
              <textarea
                id="summary-assistant-input"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                    e.preventDefault();
                    void send(input);
                  }
                }}
                rows={1}
                placeholder="问点什么…（Enter 发送，Shift+Enter 换行）"
                className={`${inputClass} max-h-28 min-h-[40px] flex-1 resize-none`}
              />
              {busy ? (
                <button
                  type="button"
                  onClick={stop}
                  className="inline-flex min-h-[40px] shrink-0 items-center gap-1.5 rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground transition-opacity duration-fast ease-out hover:opacity-90"
                >
                  <StopIcon className="h-4 w-4" aria-hidden="true" />
                  停止
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => void send(input)}
                  disabled={!input.trim()}
                  className="inline-flex min-h-[40px] shrink-0 items-center gap-1.5 rounded-lg bg-accent px-4 text-sm font-medium text-accent-foreground transition-colors duration-fast ease-out hover:bg-accent-hover disabled:opacity-40"
                >
                  <SendIcon className="h-4 w-4" aria-hidden="true" />
                  发送
                </button>
              )}
            </div>
          </div>
        </div>

        {/* 侧栏：平台课程 */}
        <aside className="space-y-3">
          <div className="rounded-xl border border-border bg-card p-4">
            <h2 className="flex items-center gap-1.5 text-sm font-semibold text-foreground">
              <BookIcon className="h-4 w-4 text-accent" aria-hidden="true" />
              我能回答的范围
            </h2>
            <p className="mt-1 text-xs text-muted-foreground">
              {stats ? `${stats.courses} 门课程 · ${stats.nodes} 个知识点已解析` : "加载中…"}
            </p>
            <div className="mt-3 space-y-2">
              {coursesLoading &&
                Array.from({ length: 3 }).map((_, index) => (
                  <Skeleton key={index} className="h-12 w-full" />
                ))}
              {!coursesLoading &&
                courses.map((c) => (
                  <div key={c.id} className="rounded-lg bg-muted px-3 py-2">
                    <div className="truncate text-xs font-medium text-foreground">{c.title}</div>
                    <div className="mt-0.5 text-[11px] text-muted-foreground">
                      {c.node_count} 个知识点 · {Math.round(c.duration / 60)} 分钟
                    </div>
                  </div>
                ))}
              {!coursesLoading && !courses.length && !serviceError && (
                <p className="py-4 text-center text-xs text-muted-foreground">
                  还没有课程接入解析
                </p>
              )}
            </div>
          </div>

          <div className="rounded-xl border border-border bg-accent-soft p-4">
            <h2 className="flex items-center gap-1.5 text-xs font-semibold text-accent">
              <SparkIcon className="h-3.5 w-3.5" aria-hidden="true" />
              两个助手的分工
            </h2>
            <dl className="mt-2 space-y-2 text-[11px] leading-relaxed text-foreground/80">
              <div>
                <dt className="font-semibold text-foreground">本页（跨课程）</dt>
                <dd>找课程、找知识点、翻笔记、看进度</dd>
              </div>
              <div>
                <dt className="font-semibold text-foreground">播放页右侧（课程助手）</dt>
                <dd>结合你看到的时间点，解释「这一段」</dd>
              </div>
            </dl>
          </div>

          <Link to="/courses" className={`${btnGhost} w-full`}>
            去课程中心
            <ChevronRightIcon className="h-4 w-4" aria-hidden="true" />
          </Link>
        </aside>
      </div>
    </div>
  );
};

export default AssistantPage;
