import { useEffect, useMemo, useRef } from "react";
import { fmtTime, type VideoNodeBrief } from "../services/aiApi";
import { AlertIcon, DiagramIcon, TimelineIcon } from "../shared/icons";
import { Skeleton } from "../shared/ui";

interface Props {
  nodes: VideoNodeBrief[];
  /** 当前播放秒数，用于高亮所处节点 */
  seconds: number;
  /** 点击节点跳转 */
  onSeek: (seconds: number) => void;
  isLoading?: boolean;
  /** 拉取失败信息（例如 AI 服务未启动） */
  error?: string;
}

/**
 * 节点时间轴：把视频切成知识点并可点击跳转。
 *
 * 交互要点：
 * - 整行是 button，天然可聚焦、可键盘激活（Enter/Space）
 * - aria-current 标记当前节点，屏幕阅读器能听出「你在这一节」
 * - 进度条用 role="progressbar" 暴露播放进度，而不是只靠颜色
 * - 自动把当前节点滚进可视区域，避免长列表里找不到自己
 */
const NodeTimeline = ({ nodes, seconds, onSeek, isLoading = false, error }: Props) => {
  const listRef = useRef<HTMLOListElement | null>(null);
  const activeRef = useRef<HTMLLIElement | null>(null);

  /** 当前处于哪个节点（线性查找即可，节点数量级很小） */
  const activeIndex = useMemo(() => {
    if (!nodes.length) return -1;
    let idx = -1;
    for (let i = 0; i < nodes.length; i += 1) {
      const node = nodes[i];
      if (seconds >= node.start && seconds < node.end) {
        idx = i;
        break;
      }
      // 已播放到最后一个节点之后
      if (i === nodes.length - 1 && seconds >= node.start) idx = i;
    }
    return idx;
  }, [nodes, seconds]);

  const activeNode = activeIndex >= 0 ? nodes[activeIndex] : undefined;
  const activeProgress = activeNode
    ? Math.min(
        1,
        Math.max(0, (seconds - activeNode.start) / Math.max(1, activeNode.end - activeNode.start))
      )
    : 0;

  // 当前节点滚动进视野（只在节点切换时触发，不随每秒播放抖动）
  useEffect(() => {
    if (activeIndex < 0) return;
    activeRef.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [activeIndex]);

  if (isLoading) {
    return (
      <div className="flex h-full flex-col rounded-xl border border-border bg-card" aria-busy="true">
        <div className="border-b border-border px-4 py-3">
          <Skeleton className="h-4 w-24" />
        </div>
        <div className="space-y-2 p-3">
          {Array.from({ length: 6 }).map((_, index) => (
            <Skeleton key={index} className="h-14 w-full" />
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex h-full flex-col rounded-xl border border-border bg-card p-4">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-foreground">
          <TimelineIcon className="h-4 w-4 text-accent" aria-hidden="true" />
          节点时间轴
        </h3>
        <div className="mt-4 flex items-start gap-2 rounded-lg border border-warning/30 bg-warning-soft px-3 py-2.5 text-xs leading-relaxed text-warning">
          <AlertIcon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>知识点未能加载：{error}</span>
        </div>
        <p className="mt-3 text-xs leading-relaxed text-muted-foreground">
          视频仍可正常观看，右侧 AI 助手可能无法定位到你看到的位置。
        </p>
      </div>
    );
  }

  if (!nodes.length) {
    return (
      <div className="flex h-full flex-col rounded-xl border border-border bg-card p-4">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-foreground">
          <TimelineIcon className="h-4 w-4 text-accent" aria-hidden="true" />
          节点时间轴
        </h3>
        <div className="mt-6 flex flex-col items-center text-center">
          <span
            className="flex h-10 w-10 items-center justify-center rounded-full bg-muted text-muted-foreground"
            aria-hidden="true"
          >
            <TimelineIcon className="h-5 w-5" />
          </span>
          <p className="mt-3 text-sm font-medium text-foreground">这门课还没有知识点节点</p>
          <p className="mt-1 max-w-[16rem] text-xs leading-relaxed text-muted-foreground">
            视频解析完成后会自动生成。当前可以先按原视频顺序观看。
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-full min-h-0 flex-col rounded-xl border border-border bg-card">
      <div className="flex items-center justify-between gap-2 border-b border-border px-4 py-3">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-foreground">
          <TimelineIcon className="h-4 w-4 text-accent" aria-hidden="true" />
          节点时间轴
        </h3>
        <span className="text-xs text-muted-foreground">{nodes.length} 个知识点</span>
      </div>

      <ol ref={listRef} className="min-h-0 flex-1 overflow-y-auto p-2" aria-label="知识点列表">
        {nodes.map((node, index) => {
          const isActive = index === activeIndex;
          const isPlayed = seconds >= node.end;
          return (
            <li key={node.index} ref={isActive ? activeRef : undefined}>
              <button
                type="button"
                onClick={() => onSeek(node.start)}
                aria-current={isActive ? "true" : undefined}
                className={`group relative w-full rounded-lg px-3 py-2.5 text-left transition-[background-color,color] duration-fast ease-out ${
                  isActive
                    ? "bg-accent-soft text-accent"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                }`}
              >
                <div className="flex items-start gap-2.5">
                  <span
                    className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded text-[11px] font-semibold tabular-nums ${
                      isActive
                        ? "bg-accent text-accent-foreground"
                        : isPlayed
                          ? "bg-muted text-muted-foreground"
                          : "bg-muted text-muted-foreground group-hover:bg-accent-soft group-hover:text-accent"
                    }`}
                    aria-hidden="true"
                  >
                    {index + 1}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="flex items-baseline justify-between gap-2">
                      <span
                        className={`line-clamp-2 text-sm leading-snug ${
                          isActive ? "font-semibold" : "font-medium"
                        }`}
                      >
                        {node.title || `第 ${index + 1} 段`}
                      </span>
                      <span className="shrink-0 font-mono text-[11px] tabular-nums opacity-80">
                        {fmtTime(node.start)}
                      </span>
                    </span>
                    {isActive && (
                      // 当前节点显示段内进度：让「看到哪了」可视，不只靠背景色
                      <span
                        className="mt-2 block h-1 w-full overflow-hidden rounded-full bg-accent/20"
                        role="progressbar"
                        aria-label="本节播放进度"
                        aria-valuemin={0}
                        aria-valuemax={100}
                        aria-valuenow={Math.round(activeProgress * 100)}
                      >
                        <span
                          className="block h-full rounded-full bg-accent transition-[width] duration-base ease-out"
                          style={{ width: `${Math.round(activeProgress * 100)}%` }}
                        />
                      </span>
                    )}
                    {isActive && node.visual_relations && (
                      // 图示关系：多模态解析独有的信息（OCR 只能认字，看不出谁指向谁）。
                      // 只在当前节点展示，避免列表被长文本撑爆。
                      <span className="mt-2 flex items-start gap-1.5 rounded-md bg-accent-soft/60 px-2 py-1.5 text-left text-[11px] leading-relaxed text-accent">
                        <DiagramIcon
                          className="mt-0.5 h-3 w-3 shrink-0"
                          aria-hidden="true"
                        />
                        <span className="min-w-0">
                          <span className="font-medium">图示</span>
                          <span className="mx-1 opacity-50">·</span>
                          {node.visual_relations}
                        </span>
                      </span>
                    )}
                  </span>
                </div>
              </button>
            </li>
          );
        })}
      </ol>
    </div>
  );
};

export default NodeTimeline;
