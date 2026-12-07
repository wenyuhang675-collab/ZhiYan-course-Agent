/**
 * 播放页课程旁听助手。
 *
 * 一个面板里融合两件事：
 *  - 上半部分：本节课知识点列表（点击跳转，随播放高亮当前节点）
 *  - 下半部分：对话（会话持久化 / 重试兜底 / 工具卡片，全部交给 ChatPanel）
 *
 * 为什么合并：知识点和对话是同一个学习动作，拆成两栏会把视频挤得很窄。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import ChatPanel from './ChatPanel';
import {
  aiApi,
  fmtTime,
  type NodeDetail,
  type StudyNote,
  type VideoNodeBrief
} from '../services/aiApi';
import { AlertIcon, ChevronDownIcon, NoteIcon, TimelineIcon } from '../shared/icons';
import { EmptyState, Skeleton } from '../shared/ui';

interface Props {
  courseId: string;
  seconds: number;
  onSeek: (seconds: number) => void;
  courseTitle?: string;
  /** 上层已拉取的知识点：传入后组件不再重复请求 */
  nodes?: VideoNodeBrief[];
  nodesLoading?: boolean;
  nodesError?: string;
}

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
  nodes: nodesProp,
  nodesLoading = false,
  nodesError
}: Props) {
  const [fetchedNodes, setFetchedNodes] = useState<VideoNodeBrief[]>([]);
  const [notes, setNotes] = useState<StudyNote[]>([]);
  const [view, setView] = useState<'chat' | 'notes'>('chat');
  const [node, setNode] = useState<NodeDetail | null>(null);
  const [toast, setToast] = useState('');
  const [outlineOpen, setOutlineOpen] = useState(true);

  const nodeIdxRef = useRef<number>(-1);
  const nodeSeqRef = useRef<number>(0);

  const nodes = nodesProp ?? fetchedNodes;
  const loading = nodesProp ? nodesLoading : nodesLoading || false;

  const activeIndex = useMemo(() => findNodeIndex(nodes, seconds), [nodes, seconds]);

  const showToast = (text: string) => {
    setToast(text);
    window.setTimeout(() => setToast(''), 1800);
  };

  // ---- 初始化：拉知识点（未由上层提供时）+ 笔记 ----
  useEffect(() => {
    let alive = true;
    void (async () => {
      if (!nodesProp) {
        try {
          const data = await aiApi.getNodes(courseId);
          if (alive) setFetchedNodes(data.nodes ?? []);
        } catch {
          /* 知识点拉不到不影响对话 */
        }
      }
      try {
        const data = await aiApi.listNotes(courseId);
        if (alive) setNotes(data.notes ?? []);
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
    const seq = ++nodeSeqRef.current;
    void (async () => {
      try {
        const data = await aiApi.nodeAt(courseId, brief.start + 0.5);
        if (seq !== nodeSeqRef.current) return;
        setNode(data.node);
      } catch {
        /* 定位失败保留旧上下文 */
      }
    })();
  }, [seconds, nodes, courseId]);

  const refreshNotes = useCallback(async () => {
    try {
      const data = await aiApi.listNotes(courseId);
      setNotes(data.notes ?? []);
    } catch {
      /* 忽略 */
    }
  }, [courseId]);

  const saveNote = useCallback(
    async (content: string) => {
      try {
        await aiApi.createNote({
          courseId,
          content,
          title: node ? `问答：${node.index}` : '学习问答',
          nodeIndex: node?.index,
          anchorSeconds: node?.start,
          source: 'USER_QUESTION'
        });
        showToast('笔记已保存');
        await refreshNotes();
      } catch (err) {
        showToast(`保存失败：${(err as Error).message}`);
      }
    },
    [courseId, node, refreshNotes]
  );

  const headerExtra = (
    <button
      type="button"
      onClick={() => {
        setView(view === 'chat' ? 'notes' : 'chat');
        if (view === 'chat') void refreshNotes();
      }}
      aria-pressed={view === 'notes'}
      className="inline-flex shrink-0 items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs font-medium text-muted-foreground transition-colors duration-fast ease-out hover:border-accent hover:text-accent"
    >
      <NoteIcon className="h-3.5 w-3.5" aria-hidden="true" />
      笔记 {notes.length}
    </button>
  );

  return (
    <div className="flex h-full min-h-0 flex-col gap-2">
      {/* 知识点大纲：折叠式，不展开时只占一行 */}
      <div className="shrink-0 overflow-hidden rounded-2xl border border-border bg-card shadow-sm">
        <button
          type="button"
          onClick={() => setOutlineOpen((v) => !v)}
          aria-expanded={outlineOpen}
          className="flex w-full items-center gap-2 px-3.5 py-2.5 text-left transition-colors duration-fast ease-out hover:bg-muted/40"
        >
          <TimelineIcon className="h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
          <span className="text-sm font-semibold text-foreground">知识点</span>
          <span className="text-xs text-muted-foreground">
            {nodes.length > 0 && activeIndex >= 0
              ? `${activeIndex + 1} / ${nodes.length}`
              : `${nodes.length} 个`}
          </span>
          {node && (
            <span className="ml-auto mr-1 min-w-0 flex-1 truncate text-right text-[11px] text-muted-foreground">
              {node.title}
            </span>
          )}
          <ChevronDownIcon
            className={`h-3.5 w-3.5 shrink-0 text-muted-foreground transition-transform duration-fast ${
              outlineOpen ? '' : '-rotate-90'
            }`}
            aria-hidden="true"
          />
        </button>

        {outlineOpen && (
          <div className="max-h-56 overflow-y-auto border-t border-border px-2 py-1.5">
            {loading && !nodes.length && (
              <div className="space-y-1.5 p-1">
                {Array.from({ length: 4 }).map((_, i) => (
                  <Skeleton key={i} className="h-8 w-full" />
                ))}
              </div>
            )}
            {nodesError && !nodes.length && (
              <div className="flex items-start gap-2 px-2 py-2 text-[11px] leading-relaxed text-warning">
                <AlertIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>{nodesError}</span>
              </div>
            )}
            {!loading && !nodes.length && !nodesError && (
              <p className="px-2 py-3 text-center text-xs text-muted-foreground">
                这节课还没有知识点，解析完成后会自动出现
              </p>
            )}
            {nodes.map((n, i) => {
              const active = i === activeIndex;
              return (
                <button
                  key={`${n.index}-${n.start}`}
                  type="button"
                  onClick={() => onSeek(n.start)}
                  aria-current={active ? 'true' : undefined}
                  className={`flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left transition-colors duration-fast ease-out ${
                    active ? 'bg-accent-soft text-accent' : 'text-muted-foreground hover:bg-muted/60'
                  }`}
                >
                  <span
                    className={`shrink-0 rounded px-1 py-0.5 font-mono text-[10px] tabular-nums ${
                      active ? 'bg-card text-accent' : 'bg-muted text-muted-foreground'
                    }`}
                  >
                    {fmtTime(n.start)}
                  </span>
                  <span className="min-w-0 flex-1 truncate text-xs">{n.title}</span>
                  {active && (
                    <span className="h-1.5 w-1.5 shrink-0 animate-pulse rounded-full bg-accent" />
                  )}
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* 对话 / 笔记 */}
      <div className="min-h-0 flex-1">
        {view === 'chat' ? (
          <ChatPanel
            mode="course"
            courseId={courseId}
            seconds={seconds}
            onSeek={onSeek}
            onSaveNote={(content) => void saveNote(content)}
            headerExtra={headerExtra}
          />
        ) : (
          <div className="flex h-full min-h-0 flex-col overflow-hidden rounded-2xl border border-border bg-card shadow-sm">
            <div className="flex items-center justify-between border-b border-border px-3 py-2">
              <button
                type="button"
                onClick={() => setView('chat')}
                className="text-xs font-medium text-accent transition-opacity hover:opacity-70"
              >
                ← 返回对话
              </button>
              <span className="text-xs text-muted-foreground">共 {notes.length} 条</span>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto p-3">
              {notes.length === 0 ? (
                <EmptyState
                  compact
                  icon={<NoteIcon className="h-5 w-5" />}
                  title="还没有笔记"
                  description="对话时点「存为笔记」，或存下某个知识点的总结。"
                />
              ) : (
                <div className="space-y-2">
                  {notes.map((n) => (
                    <div key={n.id} className="rounded-lg border border-border p-2.5">
                      <div className="flex items-center gap-1.5">
                        <span className="min-w-0 flex-1 truncate text-xs font-medium text-foreground">
                          {n.title || '(无标题)'}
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
                      </div>
                      <p className="mt-1 whitespace-pre-wrap text-[11px] leading-relaxed text-muted-foreground">
                        {n.content.length > 180 ? `${n.content.slice(0, 180)}…` : n.content}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </div>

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
