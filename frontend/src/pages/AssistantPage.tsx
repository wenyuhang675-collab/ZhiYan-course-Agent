import { useEffect, useMemo, useRef, useState } from "react";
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
      <div>
        <span className="text-xs uppercase tracking-wide text-brand">AI 学习助手</span>
        <h1 className="text-2xl font-semibold text-slate-800">问点什么</h1>
        <p className="mt-1 text-sm text-slate-500">
          我能跨课程检索知识点、翻看你的笔记和学习进度。看视频时想问「这一段讲的什么」，请到播放页右侧的课程助手提问。
        </p>
      </div>

      <div className="grid gap-5 lg:grid-cols-[1fr,300px]">
        {/* 对话区 */}
        <div className="flex h-[calc(100vh-16rem)] min-h-[520px] flex-col overflow-hidden rounded-3xl border border-blue-100 bg-white shadow-soft">
          <div className="flex items-center justify-between border-b border-blue-100 bg-blue-50/60 px-4 py-2.5">
            <div className="flex items-center gap-2">
              <span className="text-base">🤖</span>
              <span className="text-sm font-semibold text-slate-700">知言 · 跨课程助手</span>
            </div>
            {busy && (
              <span className="flex items-center gap-1.5 text-xs text-blue-600">
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-blue-500" />
                {status === "thinking" ? "思考中…" : "生成中…"}
              </span>
            )}
          </div>

          <div ref={listRef} className="flex-1 space-y-3 overflow-y-auto p-4">
            {isEmpty && (
              <div className="rounded-2xl bg-blue-50 p-4">
                <p className="text-sm leading-relaxed text-slate-700">
                  我是这个平台的 AI 学习助手，能横跨所有课程帮你找内容、翻笔记、看进度。
                </p>
                <div className="mt-3 grid gap-2 sm:grid-cols-2">
                  {SUGGESTIONS.map((q) => (
                    <button
                      key={q}
                      onClick={() => void send(q)}
                      className="rounded-xl border border-blue-200 bg-white px-3 py-2 text-left text-xs text-slate-600 transition hover:border-blue-400 hover:text-blue-600"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m) => (
              <div key={m.id} className="space-y-1.5">
                {m.role === "user" ? (
                  <div className="flex justify-end">
                    <div className="max-w-[85%] break-words rounded-2xl rounded-br-md bg-blue-500 px-3.5 py-2">
                      <AssistantMarkdown content={m.content} tone="user" />
                    </div>
                  </div>
                ) : (
                  <>
                    {m.toolCalls.map((t) => (
                      <div key={t.id} className="rounded-xl border border-blue-100 bg-blue-50/40 px-2.5 py-1.5 text-[11px] text-slate-500">
                        <span className="mr-1.5">{t.ok !== undefined ? "⚙" : "◌"}</span>
                        <span className="font-medium">{TOOL_LABELS[t.name] ?? t.name}</span>
                        {t.latency_ms !== undefined && (
                          <span className="ml-2 text-slate-400">{t.latency_ms}ms</span>
                        )}
                        {t.preview && (
                          <div className="mt-1 max-h-24 overflow-y-auto whitespace-pre-wrap rounded bg-white px-2 py-1 font-mono text-[10.5px] text-slate-500">
                            {t.preview.slice(0, 300)}
                          </div>
                        )}
                      </div>
                    ))}

                    {m.error ? (
                      <div className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-600">
                        {m.error}
                      </div>
                    ) : (
                      <div className="max-w-[92%] break-words rounded-2xl rounded-bl-md bg-slate-100 px-3.5 py-2.5">
                        <AssistantMarkdown
                          content={m.content}
                          streaming={m.streaming}
                        />
                      </div>
                    )}

                    {m.citations.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pl-1">
                        {m.citations.map((c) => (
                          <Link
                            key={`${c.course_id}-${c.node_index}-${c.idx}`}
                            to={`/courses`}
                            className="rounded-md bg-blue-50 px-2 py-0.5 text-[11px] text-blue-600 transition hover:bg-blue-100"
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
              <div className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-relaxed text-amber-700">
                ⚠ {serviceError}
              </div>
            )}
          </div>

          <div className="border-t border-blue-100 p-3">
            <div className="flex items-end gap-2">
              <textarea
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
                className="max-h-28 min-h-[38px] flex-1 resize-none rounded-xl border border-blue-200 px-3 py-2 text-sm outline-none transition focus:border-blue-500"
              />
              {busy ? (
                <button
                  onClick={stop}
                  className="shrink-0 rounded-xl bg-slate-700 px-4 py-2 text-sm text-white transition hover:bg-slate-800"
                >
                  停止
                </button>
              ) : (
                <button
                  onClick={() => void send(input)}
                  disabled={!input.trim()}
                  className="shrink-0 rounded-xl bg-blue-500 px-4 py-2 text-sm text-white transition hover:bg-blue-600 disabled:bg-slate-300"
                >
                  发送
                </button>
              )}
            </div>
          </div>
        </div>

        {/* 侧栏：平台课程 */}
        <aside className="space-y-3">
          <div className="rounded-2xl bg-white p-4 shadow-soft">
            <h2 className="text-sm font-semibold text-slate-700">📚 我能回答的范围</h2>
            <p className="mt-1 text-xs text-slate-500">
              {stats
                ? `${stats.courses} 门课程 · ${stats.nodes} 个知识点已解析`
                : "加载中…"}
            </p>
            <div className="mt-3 space-y-2">
              {courses.map((c) => (
                <div key={c.id} className="rounded-xl bg-slate-50 px-3 py-2">
                  <div className="truncate text-xs font-medium text-slate-700">{c.title}</div>
                  <div className="mt-0.5 text-[11px] text-slate-500">
                    {c.node_count} 个知识点 · {Math.round(c.duration / 60)} 分钟
                  </div>
                </div>
              ))}
              {!courses.length && !serviceError && (
                <p className="py-4 text-center text-xs text-slate-400">还没有课程接入解析</p>
              )}
            </div>
          </div>

          <div className="rounded-2xl bg-blue-50 p-4">
            <h2 className="text-xs font-semibold text-blue-700">💡 两个助手的分工</h2>
            <div className="mt-2 space-y-2 text-[11px] leading-relaxed text-blue-900/80">
              <p>
                <strong>本页（跨课程）</strong>：找课程、找知识点、翻笔记、看进度
              </p>
              <p>
                <strong>播放页右侧（课程助手）</strong>：结合你看到的时间点，解释「这一段」
              </p>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
};

export default AssistantPage;
