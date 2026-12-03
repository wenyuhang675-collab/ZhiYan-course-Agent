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

interface Props {
  courseId: string;
  seconds: number;
  onSeek: (seconds: number) => void;
  courseTitle?: string;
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
  "死锁的四个必要条件是什么？",
  "帮我总结当前知识点"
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

export default function CourseAIAssistant({ courseId, seconds, onSeek, courseTitle }: Props) {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [status, setStatus] = useState<"idle" | "thinking" | "streaming">("idle");
  const [node, setNode] = useState<NodeDetail | null>(null);
  const [nodes, setNodes] = useState<VideoNodeBrief[]>([]);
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

  const showToast = (text: string) => {
    setToast(text);
    window.setTimeout(() => setToast(""), 1800);
  };

  // ---- 初始化：拉知识点列表 + 笔记 ----
  useEffect(() => {
    let alive = true;
    void (async () => {
      try {
        const data = await aiApi.getNodes(courseId);
        if (!alive) return;
        setNodes(data.nodes ?? []);
        setServiceError("");
      } catch (err) {
        if (!alive) return;
        setServiceError((err as Error).message);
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
  }, [courseId]);

  // ---- 进度对齐：仅跨节点时才请求 node-at ----
  useEffect(() => {
    if (!nodes.length) return;
    const idx = findNodeIndex(nodes, seconds);
    if (idx === nodeIdxRef.current) return;
    nodeIdxRef.current = idx;
    const brief = nodes[idx];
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
      showToast("✓ 笔记已保存");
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
                    ? { ...t, ok: evt.data.ok, preview: evt.data.preview, latency_ms: evt.data.latency_ms }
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
    <div className="flex h-full flex-col overflow-hidden rounded-3xl border border-blue-100 bg-white shadow-soft">
      {/* 标题栏 */}
      <div className="bg-blue-500 px-4 py-3 text-white">
        <div className="flex items-center justify-between gap-2">
          <div className="min-w-0">
            <h3 className="truncate font-semibold">🤖 课程 AI 助手</h3>
            <p className="truncate text-xs text-blue-100">{courseTitle || "正在学习"}</p>
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            <button
              onClick={() => {
                setView(view === "chat" ? "notes" : "chat");
                if (view === "chat") void refreshNotes();
              }}
              className="rounded-lg bg-blue-600 px-2.5 py-1 text-xs transition-colors hover:bg-blue-700"
            >
              📝 笔记 {notes.length}
            </button>
          </div>
        </div>

        {/* 当前节点上下文条 */}
        <div className="mt-2 flex items-center gap-2 rounded-lg bg-blue-600/60 px-2.5 py-1.5 text-xs">
          <span className="shrink-0 rounded bg-white/20 px-1.5 py-0.5 font-mono">{nodeRange || "--:--"}</span>
          <span className="min-w-0 flex-1 truncate">{node?.title || "定位中…"}</span>
          {node && (
            <button
              onClick={() =>
                void saveNote({
                  content: node.summary,
                  title: node.title,
                  nodeIndex: node.index,
                  anchorSeconds: node.start,
                  source: "AUTO_SUMMARY"
                })
              }
              className="shrink-0 rounded bg-white/20 px-2 py-0.5 transition-colors hover:bg-white/30"
              title="把本节总结存为笔记"
            >
              保存本节
            </button>
          )}
        </div>
      </div>

      {/* 主体 */}
      {view === "chat" ? (
        <>
          <div ref={listRef} className="flex-1 space-y-3 overflow-y-auto p-3.5">
            {messages.length === 0 && (
              <div className="rounded-2xl bg-blue-50 p-3.5">
                <p className="text-sm leading-relaxed text-slate-700">
                  我是这门课的陪读助手。你在视频里看到哪，我就知道哪——<br />
                  问「这里讲的什么」「刚才那句什么意思」都行。
                </p>
                <div className="mt-3 space-y-1.5">
                  {SUGGESTIONS.map((q) => (
                    <button
                      key={q}
                      onClick={() => send(q)}
                      className="block w-full rounded-xl border border-blue-200 bg-white px-3 py-2 text-left text-xs text-slate-600 transition-colors hover:border-blue-400 hover:text-blue-600"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m) => (
              <MessageBubble
                key={m.id}
                msg={m}
                onSeek={onSeek}
                onSave={saveNote}
              />
            ))}

            {status === "thinking" && (
              <div className="flex items-center gap-2 text-xs text-slate-500">
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-blue-500" />
                正在定位你看到的知识点…
              </div>
            )}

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
                    send(input);
                  }
                }}
                rows={1}
                placeholder="问点什么…（Enter 发送）"
                className="max-h-24 min-h-[36px] flex-1 resize-none rounded-xl border border-blue-200 px-3 py-2 text-sm outline-none transition-colors focus:border-blue-500"
              />
              {busy ? (
                <button
                  onClick={stop}
                  className="shrink-0 rounded-xl bg-slate-700 px-3.5 py-2 text-sm text-white transition-colors hover:bg-slate-800"
                >
                  停止
                </button>
              ) : (
                <button
                  onClick={() => send(input)}
                  disabled={!input.trim()}
                  className="shrink-0 rounded-xl bg-blue-500 px-3.5 py-2 text-sm text-white transition-colors hover:bg-blue-600 disabled:bg-slate-300"
                >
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
        <div className="pointer-events-none fixed bottom-6 left-1/2 z-50 -translate-x-1/2 rounded-lg bg-slate-900 px-3.5 py-2 text-xs text-white shadow-lg">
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
        <div className="max-w-[85%] break-words rounded-2xl rounded-br-md bg-blue-500 px-3.5 py-2">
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
            onClick={() => setOpenThinking((v) => !v)}
            className="text-[11px] text-slate-400 transition-colors hover:text-blue-600"
          >
            {openThinking ? "▾" : "▸"} 💭 {msg.streaming ? "思考中…" : "查看思考过程"}
          </button>
          {openThinking && (
            <div className="mt-1 max-h-36 overflow-y-auto whitespace-pre-wrap rounded-lg bg-slate-50 px-2.5 py-2 text-[11px] leading-relaxed text-slate-500">
              {msg.thinking}
            </div>
          )}
        </div>
      )}

      {msg.error ? (
        <div className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-600">
          {msg.error}
        </div>
      ) : (
        <div className="max-w-[92%] break-words rounded-2xl rounded-bl-md bg-slate-100 px-3.5 py-2.5">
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
              onClick={() => onSeek(c.start)}
              className="rounded-md bg-blue-50 px-2 py-0.5 text-[11px] text-blue-600 transition-colors hover:bg-blue-100"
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
            className="text-[11px] text-slate-400 transition-colors hover:text-blue-600 disabled:text-emerald-600"
          >
            {saved ? "✓ 已保存为笔记" : "📌 保存为笔记"}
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
    <div className="rounded-xl border border-blue-100 bg-blue-50/40">
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-1.5 px-2.5 py-1.5 text-left text-[11px] text-slate-500 transition-colors hover:text-blue-600"
      >
        <span>{done ? "⚙" : "◌"}</span>
        <span className="font-medium">{label}</span>
        {call.args?.query != null && String(call.args.query) && (
          <span className="min-w-0 flex-1 truncate text-slate-400">
            {String(call.args.query)}…
          </span>
        )}
        {call.latency_ms !== undefined && (
          <span className="shrink-0 text-[10px] text-slate-400">{call.latency_ms}ms</span>
        )}
        <span className="shrink-0 text-[10px]">{open ? "▾" : "▸"}</span>
      </button>
      {open && (
        <div className="border-t border-blue-100 px-2.5 py-2 text-[11px] leading-relaxed">
          {call.args && (
            <pre className="mb-1 overflow-x-auto whitespace-pre-wrap rounded bg-white px-2 py-1 font-mono text-slate-500">
              {JSON.stringify(call.args, null, 2)}
            </pre>
          )}
          {call.preview && (
            <pre className="max-h-32 overflow-auto whitespace-pre-wrap rounded bg-white px-2 py-1 font-mono text-slate-500">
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
    if (source === "AUTO_SUMMARY") return "bg-emerald-50 text-emerald-600";
    if (source === "TEACHER_ADDITION") return "bg-purple-50 text-purple-600";
    return "bg-blue-50 text-blue-600";
  };

  return (
    <div className="flex flex-1 flex-col overflow-hidden">
      <div className="border-b border-blue-100 p-2.5">
        <input
          value={keyword}
          onChange={(e) => onKeyword(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") onSearch();
          }}
          placeholder="搜索笔记…（回车）"
          className="w-full rounded-lg border border-blue-200 px-2.5 py-1.5 text-xs outline-none focus:border-blue-500"
        />
      </div>
      <div className="flex-1 space-y-2 overflow-y-auto p-2.5">
        {notes.length === 0 && (
          <p className="py-10 text-center text-xs leading-relaxed text-slate-400">
            还没有笔记
            <br />
            对话时点「保存为笔记」即可
          </p>
        )}
        {notes.map((n) => (
          <div key={n.id} className="rounded-xl border border-blue-100 p-2.5">
            <div className="mb-1 flex items-center gap-1.5">
              <span className={`rounded px-1.5 py-0.5 text-[10px] ${chipClass(n.source)}`}>
                {n.source_label || "笔记"}
              </span>
              <span className="min-w-0 flex-1 truncate text-xs font-medium text-slate-700">
                {n.title || "(无标题)"}
              </span>
              {n.anchor_seconds != null && (
                <button
                  onClick={() => onSeek(n.anchor_seconds as number)}
                  className="shrink-0 rounded border border-blue-200 px-1.5 py-0.5 text-[10px] text-blue-600 transition-colors hover:bg-blue-50"
                >
                  {fmtTime(n.anchor_seconds)} 跳转
                </button>
              )}
              <button
                onClick={() => void onDelete(n.id)}
                className="shrink-0 px-1 text-sm text-slate-300 transition-colors hover:text-red-500"
                title="删除"
              >
                ×
              </button>
            </div>
            <p className="whitespace-pre-wrap text-[11px] leading-relaxed text-slate-500">
              {n.content.length > 180 ? `${n.content.slice(0, 180)}…` : n.content}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
