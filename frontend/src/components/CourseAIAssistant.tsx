/**
 * 播放页课程旁听助手。
 *
 * 只保留「当前播放到哪个知识点」的定位逻辑与笔记面板；
 * 对话 UI / 会话持久化 / 重试兜底全部交给共享的 ChatPanel。
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import ChatPanel from './ChatPanel';
import { aiApi, fmtTime, type NodeDetail, type StudyNote, type VideoNodeBrief } from '../services/aiApi';
import { ChevronRightIcon, NoteIcon } from '../shared/icons';
import { EmptyState } from '../shared/ui';

interface Props {
  courseId: string;
  seconds: number;
  onSeek: (seconds: number) => void;
  courseTitle?: string;
  /** 上层已拉取的知识点：传入后组件不再重复请求 */
  nodes?: VideoNodeBrief[];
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
  nodes: nodesProp
}: Props) {
  const [fetchedNodes, setFetchedNodes] = useState<VideoNodeBrief[]>([]);
  const [notes, setNotes] = useState<StudyNote[]>([]);
  const [view, setView] = useState<'chat' | 'notes'>('chat');
  const [node, setNode] = useState<NodeDetail | null>(null);
  const [toast, setToast] = useState('');

  const nodeIdxRef = useRef<number>(-1);
  // 进度对齐请求序号，防止并发响应乱序覆盖
  const nodeSeqRef = useRef<number>(0);

  // 上层传了节点就直接用，避免同一份数据请求两遍
  const nodes = nodesProp ?? fetchedNodes;

  const showToast = (text: string) => {
    setToast(text);
    window.setTimeout(() => setToast(''), 1800);
  };

  // ---- 初始化：拉知识点列表（未由上层提供时）+ 笔记 ----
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
    // 快速拖动进度条时会有多个 nodeAt 并发，用序号丢弃过期响应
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
    <div className="flex h-full min-h-0 flex-col overflow-hidden">
      {view === 'chat' ? (
        <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-2xl border border-border bg-card shadow-sm">
          {/* 当前节点上下文条：告诉用户「助手现在知道你在看哪里」 */}
          <div className="flex items-center gap-2 border-b border-border bg-muted px-4 py-2 text-xs">
            <span className="shrink-0 rounded bg-card px-1.5 py-0.5 font-mono text-[11px] tabular-nums text-muted-foreground">
              {node ? `${fmtTime(node.start)}–${fmtTime(node.end)}` : '--:--'}
            </span>
            <span className="min-w-0 flex-1 truncate text-muted-foreground">
              {node?.title || '正在定位知识点…'}
            </span>
          </div>
          <div className="min-h-0 flex-1">
            <ChatPanel
              mode="course"
              courseId={courseId}
              seconds={seconds}
              onSeek={onSeek}
              onSaveNote={(content) => void saveNote(content)}
              headerExtra={headerExtra}
              className="rounded-none border-0 shadow-none"
            />
          </div>
        </div>
      ) : (
        <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-2xl border border-border bg-card shadow-sm">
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
          <div className="border-t border-border p-2">
            <button
              type="button"
              onClick={() => setView('chat')}
              className="inline-flex w-full items-center justify-center gap-1 rounded-lg px-3 py-1.5 text-xs text-muted-foreground transition-colors duration-fast ease-out hover:text-accent"
            >
              回到对话
              <ChevronRightIcon className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>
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
