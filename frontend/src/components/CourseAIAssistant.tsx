import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import AssistantMarkdown from "./AssistantMarkdown";
import {
  aiApi,
  fmtTime,
  streamChat,
  type Citation,
  type NodeDetail,
  type StudyNote,
  type ToolCall,
  type VideoNodeBrief
} from "../services/aiApi";
import {
  AlertIcon,
  CheckIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  NoteIcon,
  SendIcon,
  SparkIcon,
  StopIcon
} from "../shared/icons";
import { EmptyState, Spinner } from "../shared/ui";

interface Props {
  courseId: string;
  seconds: number;
  onSeek: (seconds: number) => void;
  courseTitle?: string;
  /** 上层已拉取的知识点：传入后组件不再重复请求 */
  nodes?: VideoNodeBrief[];
}

interface Msg {
  id: string;
  role: "user" | "assistant";
  content: string;
  thinking: string;
  toolCalls: ToolCall[];
  citations: Citation[];
  nodeIndex?: number;
  anchorSeconds?: number;
  streaming?: boolean;
  error?: string;
}

const SUGGESTIONS = [
  "这一节讲的什么？",
  "帮我总结当前知识点",
  "把一个关键概念解释得再简单些"
];

/** 本地二分查找：秒数落在哪个知识点里（不发请求）。 */
function findNodeIndex(nodes: VideoNodeBrief[], seconds: number): number {
  if (!nodes.length) return -1;
  let lo = 0;
  let hi = nodes.length - 1;
  let ans = 0;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (nodes[mid].start <= seconds) {
      ans = mid;
      lo = mid + 1;
    } else {
      hi = mid - 1;
    }
  }
  return ans;
}

export default function CourseAIAssistant({
  courseId,
  seconds,
  onSeek,
  courseTitle,
  nodes: nodesProp
}: Props) {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [status, setStatus] = useState<"idle" | "thinking" | "streaming">("idle");
  const [node, setNode] = useState<NodeDetail | null>(null);
  const [fetchedNodes, setFetchedNodes] = useState<VideoNodeBrief[]>([]);
  const [notes, setNotes] = useState<StudyNote[]>([]);
  const [view, setView] = useState<"chat" | "notes">("chat");
  const [keyword, setKeyword] = useState("");
  const [toast, setToast] = useState("");
  const [serviceError, setServiceError] = useState("");

  const abortRef = useRef<(() => void) | null>(null);
  const sessionRef = useRef<string | null>(null);
  const nodeIdxRef = useRef<number>(-1);
  // 进度对齐请求序号，防止并发响应乱序覆盖
  const nodeSeqRef = useRef<number>(0);
  const listRef = useRef<HTMLDivElement | null>(null);

  // 上层传了节点就直接用，避免同一份数据请求两遍
  const nodes = nodesProp ?? fetchedNodes;

  const showToast = (text: string) => {
    setToast(text);
    window.setTimeout(() => setToast(""), 1800);
  };

  // ---- 初始化：拉知识点列表（未由上层提供时）+ 笔记 ----
  useEffect(() => {
    let alive = true;
    void (async () => {
      if (!nodesProp) {
        try {
          const data = await aiApi.getNodes(courseId);
          if (!alive) return;
          setFetchedNodes(data.nodes ?? []);
          setServiceError("");
        } catch (err) {
          if (!alive) return;
          setServiceError((err as Error).message);
        }
      }
      try {
        const data = await aiApi.listNotes(courseId);
        if (!alive) return;
        setNotes(data.notes ?? []);
      } catch {
        /* 笔记拉不到不影响对话 */
      }
    })();
    return () => {
      alive = false;
    };
  }, [courseId, nodesProp]);

  // ---- 进度对齐：仅跨节点时才请求 node-at ----
  useEffect(() => {
    if (!nodes.length) return;
    const idx = findNodeIndex(nodes, seconds);
    if (idx === nodeIdxRef.current) return;
    nodeIdxRef.current = idx;
    const brief = nodes[idx];
    if (!brief) return;
    // 请求序号守卫：快速跳转（拖动进度条）时会有多个 nodeAt 并发，
    // 晚发的请求可能先返回，若不校验就会把上下文覆盖成旧节点的内容。
    const seq = ++nodeSeqRef.current;
    void (async () => {
      try {
        const data = await aiApi.nodeAt(courseId, brief.start + 0.5);
        if (seq !== nodeSeqRef.current) return; // 已有更新的请求，丢弃
        setNode(data.node);
      } catch {
        /* 定位失败保留旧上下文 */
      }
    })();
  }, [seconds, nodes, courseId]);

  // ---- 消息自动滚底 ----
  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, status]);

  const refreshNotes = useCallback(async () => {
    try {
      const data = await aiApi.listNotes(courseId, keyword);
      setNotes(data.notes ?? []);
    } catch {
      /* 忽略 */
    }
  }, [courseId, keyword]);

  const saveNote = async (opts: {
    content: string;
    title?: string;
    nodeIndex?: number;
    anchorSeconds?: number;
    source: string;
  }) => {
    try {
      await aiApi.createNote({
        courseId,
        content: opts.content,
        title: opts.title,
        nodeIndex: opts.nodeIndex,
        anchorSeconds: opts.anchorSeconds,
        source: opts.source
      });
      showToast("笔记已保存");
      await refreshNotes();
    } catch (err) {
      showToast(`保存失败：${(err as Error).message}`);
    }
  };

  const send = (text: string) => {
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
      nodeIndex: node?.index,
      anchorSeconds: node?.start,
      streaming: true
    };
    setMessages((prev) => [...prev, userMsg, asstMsg]);
    setStatus("thinking");
    setInput("");
    setServiceError("");

    const patch = (fn: (m: Msg) => Msg) =>
      setMessages((prev) => prev.map((m) => (m.id === asstMsg.id ? fn(m) : m)));

    const abort = streamChat(
      courseId,
      { message: content, seconds, sessionId: sessionRef.current ?? undefined },
      {
        onEvent: (evt) => {
          switch (evt.event) {
            case "meta": {
              const sid = (evt.data as { session_id?: string }).session_id;
              if (sid) sessionRef.current = sid;
              break;
            }
            case "node_context": {
              setNode(evt.data);
              patch((m) => ({ ...m, nodeIndex: evt.data.index, anchorSeconds: evt.data.start }));
              break;
            }
            case "thinking": {
              patch((m) => ({ ...m, thinking: m.thinking + evt.data.text }));
              break;
            }
            case "tool_call": {
              patch((m) => ({ ...m, toolCalls: [...m.toolCalls, evt.data] }));
              break;
            }
            case "tool_result": {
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
            }
            case "citations": {
              patch((m) => ({ ...m, citations: evt.data }));
              break;
            }
            case "token": {
              setStatus("streaming");
              patch((m) => ({ ...m, content: m.content + evt.data.text }));
              break;
            }
            case "done": {
              patch((m) => ({ ...m, streaming: false, content: m.content || evt.data.content }));
              break;
            }
            case "error": {
              patch((m) => ({ ...m, streaming: false, error: evt.data.message }));
              setServiceError(evt.data.message);
              break;
            }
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

  const nodeRange = useMemo(() => {
    if (!node) return "";
    return `${fmtTime(node.start)}–${fmtTime(node.end)}`;
  }, [node]);

  const busy = status !== "idle";

  return (
    <div className="flex h-full min-h-0 flex-col overflow-hidden rounded-xl border border-border bg-card">
      {/* 标题栏 */}
      <div className="border-b border-border bg-card px-4 py-3">
        <div className="flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2">
            <SparkIcon className="h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
            <h2 className="truncate text-sm font-semibold text-foreground">课程 AI 助手</h2>
          </div>
          <button
            type="button"
            onClick={() => {
              setView(view === "chat" ? "notes" : "chat");
              if (view === "chat") void refreshNotes();
            }}
            aria-pressed={view === "notes"}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-md border border-border px-2.5 py-1 text-xs font-medium text-muted-foreground transition-colors duration-fast ease-out hover:border-accent hover:text-accent"
          >
            <NoteIcon className="h-3.5 w-3.5" aria-hidden="true" />
            笔记 {notes.length}
          </button>
        </div>

        {/* 当前节点上下文条：告诉用户「助手现在知道你在看哪里」 */}
        <div className="mt-2 flex items-center gap-2 rounded-md bg-muted px-2.5 py-1.5 text-xs">
          <span className="shrink-0 rounded bg-card px-1.5 py-0.5 font-mono text-[11px] tabular-nums text-muted-foreground">
            {nodeRange || "--:--"}
          </span>
          <span className="min-w-0 flex-1 truncate text-muted-foreground">
            {node?.title || "正在定位知识点…"}
          </span>
          {node && (
            <button
              type="button"
              onClick={() =>
                void saveNote({
                  content: node.summary,
                  title: node.title,
                  nodeIndex: node.index,
                  anchorSeconds: node.start,
                  source: "AUTO_SUMMARY"
                })
              }
              className="shrink-0 rounded bg-card px-2 py-0.5 text-[11px] font-medium text-accent transition-colors duration-fast ease-out hover:bg-accent-soft"
            >
              存为笔记
            </button>
          )}
        </div>
      </div>

      {/* 主体 */}
      {view === "chat" ? (
        <>
          <div ref={listRef} className="min-h-0 flex-1 space-y-3 overflow-y-auto p-3.5">
            {messages.length === 0 && (
              <div className="rounded-lg border border-border bg-muted/50 p-3.5">
                <p className="text-sm leading-relaxed text-foreground">
                  我是这门课的陪读助手。你在视频里看到哪，我就知道哪 ——
                  问「这里讲的什么」「刚才那句什么意思」都行。
                </p>
                <div className="mt-3 space-y-1.5">
                  {SUGGESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => send(q)}
                      className="flex w-full items-center justify-between gap-2 rounded-lg border border-border bg-card px-3 py-2 text-left text-xs text-muted-foreground transition-colors duration-fast ease-out hover:border-accent hover:text-accent"
                    >
                      <span>{q}</span>
                      <ChevronRightIcon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m) => (
              <MessageBubble key={m.id} msg={m} onSeek={onSeek} onSave={saveNote} />
            ))}

            {status === "thinking" && (
              <div className="flex items-center gap-2 text-xs text-muted-foreground" role="status">
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-accent" />
                正在定位你看到的知识点…
              </div>
            )}

            {serviceError && (
              <div className="flex items-start gap-2 rounded-lg border border-warning/30 bg-warning-soft px-3 py-2 text-xs leading-relaxed text-warning">
                <AlertIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>{serviceError}</span>
              </div>
            )}
          </div>

          <div className="border-t border-border p-3">
            <div className="flex items-end gap-2">
              <label htmlFor="course-assistant-input" className="sr-only">
                向课程助手提问
              </label>
              <textarea
                id="course-assistant-input"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                    e.preventDefault();
                    send(input);
                  }
                }}
                rows={1}
                placeholder="问点什么…（Enter 发送）"
                className="max-h-24 min-h-[40px] flex-1 resize-none rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground transition-colors duration-fast ease-out placeholder:text-muted-foreground/70 focus:border-accent focus:outline-none focus:ring-2 focus:ring-ring/30"
              />
              {busy ? (
                <button
                  type="button"
                  onClick={stop}
                  className="inline-flex min-h-[40px] shrink-0 items-center gap-1.5 rounded-lg bg-primary px-3.5 text-sm font-medium text-primary-foreground transition-colors duration-fast ease-out hover:opacity-90"
                >
                  <StopIcon className="h-4 w-4" aria-hidden="true" />
                  停止
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => send(input)}
                  disabled={!input.trim()}
                  className="inline-flex min-h-[40px] shrink-0 items-center gap-1.5 rounded-lg bg-accent px-3.5 text-sm font-medium text-accent-foreground transition-colors duration-fast ease-out hover:bg-accent-hover disabled:opacity-40"
                >
                  <SendIcon className="h-4 w-4" aria-hidden="true" />
                  发送
                </button>
              )}
            </div>
          </div>
        </>
      ) : (
        <NotesPanel
          notes={notes}
          keyword={keyword}
          onKeyword={setKeyword}
          onSearch={() => void refreshNotes()}
          onSeek={onSeek}
          onDelete={async (id) => {
            try {
              await aiApi.deleteNote(id);
              showToast("已删除");
              await refreshNotes();
            } catch (err) {
              showToast(`删除失败：${(err as Error).message}`);
            }
          }}
        />
      )}

      {toast && (
        <div
          role="status"
          className="pointer-events-none fixed bottom-6 left-1/2 z-50 -translate-x-1/2 rounded-lg bg-primary px-3.5 py-2 text-xs text-primary-foreground shadow-lift"
        >
          {toast}
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ 消息气泡 */

function MessageBubble({
  msg,
  onSeek,
  onSave
}: {
  msg: Msg;
  onSeek: (s: number) => void;
  onSave: (opts: {
    content: string;
    title?: string;
    nodeIndex?: number;
    anchorSeconds?: number;
    source: string;
  }) => Promise<void>;
}) {
  const [openThinking, setOpenThinking] = useState(false);
  const [saved, setSaved] = useState(false);
  // 正文里只有命中已知引用时才渲染成角标，避免把 [1] 这类普通文本误标
  const citeIdx = new Set(msg.citations.map((c) => c.idx));

  if (msg.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] break-words rounded-lg rounded-br-sm bg-accent px-3.5 py-2">
          <AssistantMarkdown content={msg.content} tone="user" />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-1.5">
      {msg.toolCalls.map((t) => (
        <ToolCallCard key={t.id} call={t} />
      ))}

      {msg.thinking && (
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
            {msg.streaming ? "思考中…" : "查看思考过程"}
          </button>
          {openThinking && (
            <div className="mt-1 max-h-36 overflow-y-auto whitespace-pre-wrap rounded-md bg-muted px-2.5 py-2 text-[11px] leading-relaxed text-muted-foreground">
              {msg.thinking}
            </div>
          )}
        </div>
      )}

      {msg.error ? (
        <div className="flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2 text-xs leading-relaxed text-destructive">
          <AlertIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{msg.error}</span>
        </div>
      ) : (
        <div className="max-w-[92%] break-words rounded-lg rounded-bl-sm bg-muted px-3.5 py-2.5">
          <AssistantMarkdown
            content={msg.content}
            streaming={msg.streaming}
            citeIndexes={citeIdx}
            onCitationClick={onSeek}
          />
        </div>
      )}

      {msg.citations.length > 0 && (
        <div className="flex flex-wrap gap-1.5 pl-1">
          {msg.citations.map((c) => (
            <button
              key={`${c.idx}-${c.node_index}`}
              type="button"
              onClick={() => onSeek(c.start)}
              className="rounded border border-border bg-card px-2 py-0.5 text-[11px] text-accent transition-colors duration-fast ease-out hover:border-accent hover:bg-accent-soft"
              title={c.snippet}
            >
              [{c.idx}] {fmtTime(c.start)} {c.title.slice(0, 12)}
            </button>
          ))}
        </div>
      )}

      {msg.content && !msg.streaming && !msg.error && (
        <div className="pl-1">
          <button
            type="button"
            onClick={async () => {
              await onSave({
                content: msg.content,
                title: msg.nodeIndex != null ? `问答：${msg.nodeIndex}` : "学习问答",
                nodeIndex: msg.nodeIndex,
                anchorSeconds: msg.anchorSeconds,
                source: "USER_QUESTION"
              });
              setSaved(true);
            }}
            disabled={saved}
            className="inline-flex items-center gap-1 text-[11px] text-muted-foreground transition-colors duration-fast ease-out hover:text-accent disabled:text-success"
          >
            <CheckIcon className="h-3 w-3" aria-hidden="true" />
            {saved ? "已保存为笔记" : "保存为笔记"}
          </button>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ 工具卡片 */

const TOOL_LABELS: Record<string, string> = {
  search_nodes: "检索本节课知识点",
  list_outline: "列出课程大纲"
};

function ToolCallCard({ call }: { call: ToolCall }) {
  const [open, setOpen] = useState(false);
  const label = TOOL_LABELS[call.name] ?? call.name;
  const done = call.ok !== undefined;

  return (
    <div className="rounded-lg border border-border bg-muted/40">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="flex w-full items-center gap-1.5 px-2.5 py-1.5 text-left text-[11px] text-muted-foreground transition-colors duration-fast ease-out hover:text-accent"
      >
        {done ? (
          <CheckIcon className="h-3 w-3 shrink-0 text-success" aria-hidden="true" />
        ) : (
          <Spinner className="h-3 w-3 shrink-0" />
        )}
        <span className="font-medium">{label}</span>
        {call.args?.query != null && String(call.args.query) && (
          <span className="min-w-0 flex-1 truncate text-muted-foreground/80">
            {String(call.args.query)}…
          </span>
        )}
        {call.latency_ms !== undefined && (
          <span className="shrink-0 text-[10px] tabular-nums">{call.latency_ms}ms</span>
        )}
        {open ? (
          <ChevronDownIcon className="h-3 w-3 shrink-0" aria-hidden="true" />
        ) : (
          <ChevronRightIcon className="h-3 w-3 shrink-0" aria-hidden="true" />
        )}
      </button>
      {open && (
        <div className="border-t border-border px-2.5 py-2 text-[11px] leading-relaxed">
          {call.args && (
            <pre className="mb-1 overflow-x-auto whitespace-pre-wrap rounded bg-card px-2 py-1 font-mono text-muted-foreground">
              {JSON.stringify(call.args, null, 2)}
            </pre>
          )}
          {call.preview && (
            <pre className="max-h-32 overflow-auto whitespace-pre-wrap rounded bg-card px-2 py-1 font-mono text-muted-foreground">
              {call.preview}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ 笔记面板 */

function NotesPanel({
  notes,
  keyword,
  onKeyword,
  onSearch,
  onSeek,
  onDelete
}: {
  notes: StudyNote[];
  keyword: string;
  onKeyword: (v: string) => void;
  onSearch: () => void;
  onSeek: (s: number) => void;
  onDelete: (id: string) => Promise<void>;
}) {
  const chipClass = (source: string) => {
    if (source === "AUTO_SUMMARY") return "bg-success-soft text-success";
    if (source === "TEACHER_ADDITION") return "bg-warning-soft text-warning";
    return "bg-accent-soft text-accent";
  };

  return (
    <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
      <div className="border-b border-border p-2.5">
        <label htmlFor="note-search" className="sr-only">
          搜索笔记
        </label>
        <input
          id="note-search"
          value={keyword}
          onChange={(e) => onKeyword(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") onSearch();
          }}
          placeholder="搜索笔记…（回车）"
          className="w-full rounded-lg border border-border bg-card px-2.5 py-1.5 text-xs text-foreground transition-colors duration-fast ease-out placeholder:text-muted-foreground/70 focus:border-accent focus:outline-none focus:ring-2 focus:ring-ring/30"
        />
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto p-2.5">
        {notes.length === 0 ? (
          <EmptyState
            compact
            icon={<NoteIcon className="h-5 w-5" />}
            title="还没有笔记"
            description="对话时点「保存为笔记」，或存下某个知识点的总结。"
          />
        ) : (
          <div className="space-y-2">
            {notes.map((n) => (
              <div key={n.id} className="rounded-lg border border-border p-2.5">
                <div className="mb-1 flex items-center gap-1.5">
                  <span className={`rounded px-1.5 py-0.5 text-[10px] ${chipClass(n.source)}`}>
                    {n.source_label || "笔记"}
                  </span>
                  <span className="min-w-0 flex-1 truncate text-xs font-medium text-foreground">
                    {n.title || "(无标题)"}
                  </span>
                  {n.anchor_seconds != null && (
                    <button
                      type="button"
                      onClick={() => onSeek(n.anchor_seconds as number)}
                      className="shrink-0 rounded border border-border px-1.5 py-0.5 text-[10px] text-accent transition-colors duration-fast ease-out hover:bg-accent-soft"
                    >
                      {fmtTime(n.anchor_seconds)} 跳转
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => void onDelete(n.id)}
                    aria-label={`删除笔记「${n.title || "无标题"}」`}
                    className="shrink-0 rounded p-0.5 text-muted-foreground transition-colors duration-fast ease-out hover:text-destructive"
                  >
                    <CloseMiniIcon />
                  </button>
                </div>
                <p className="whitespace-pre-wrap text-[11px] leading-relaxed text-muted-foreground">
                  {n.content.length > 180 ? `${n.content.slice(0, 180)}…` : n.content}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

/** 笔记删除的 × 图标（小尺寸，单独定义避免每次引入 */
function CloseMiniIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      className="h-3.5 w-3.5"
      aria-hidden="true"
      focusable="false"
    >
      <path d="M6 6l12 12M18 6L6 18" />
    </svg>
  );
}
