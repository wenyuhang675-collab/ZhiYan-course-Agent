import type { ReactNode } from "react";

/**
 * 通用 UI 原语（规范 §8）。
 *
 * 这里只放「跨页面复用、无业务状态」的东西：空状态、骨架屏、按钮样式。
 * 颜色全部走 Tailwind 语义类（映射到 CSS 变量），不写裸色值。
 */

/* ---------------------------------------------------------------- 按钮样式 */

/** 主按钮：强调色实底 */
export const btnPrimary =
  "inline-flex min-h-[44px] items-center justify-center gap-2 rounded-lg bg-accent px-5 text-sm font-semibold text-accent-foreground transition-[background-color,box-shadow,transform] duration-fast ease-out hover:bg-accent-hover hover:shadow-soft active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50";

/** 次按钮：描边 */
export const btnSecondary =
  "inline-flex min-h-[44px] items-center justify-center gap-2 rounded-lg border border-border bg-card px-5 text-sm font-semibold text-foreground transition-[background-color,border-color,transform] duration-fast ease-out hover:border-accent hover:text-accent active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50";

/** 轻量按钮：纯文字 */
export const btnGhost =
  "inline-flex min-h-[36px] items-center justify-center gap-2 rounded-lg px-3 text-sm font-medium text-muted-foreground transition-colors duration-fast ease-out hover:bg-muted hover:text-foreground active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50";

/** 输入框统一样式（label 关联由调用方保证） */
export const inputClass =
  "w-full rounded-lg border border-border bg-card px-3.5 py-2.5 text-sm text-foreground transition-colors duration-fast ease-out placeholder:text-muted-foreground/70 hover:border-secondary focus:border-accent focus:outline-none focus:ring-2 focus:ring-ring/30";

/* ---------------------------------------------------------------- 骨架屏 */

export const Skeleton = ({ className = "" }: { className?: string }) => (
  <div className={`skeleton ${className}`} aria-hidden="true" />
);

/** 课程卡片骨架：与真实卡片同高，避免列表加载完的跳动 */
export const CourseCardSkeleton = () => (
  <div className="overflow-hidden rounded-xl border border-border bg-card">
    <Skeleton className="h-44 w-full rounded-none" />
    <div className="space-y-3 p-4">
      <Skeleton className="h-5 w-4/5" />
      <Skeleton className="h-3.5 w-full" />
      <Skeleton className="h-3.5 w-3/4" />
      <div className="flex gap-2 pt-2">
        <Skeleton className="h-9 flex-1" />
        <Skeleton className="h-9 flex-1" />
      </div>
    </div>
  </div>
);

/* ---------------------------------------------------------------- 空状态 */

interface EmptyStateProps {
  /** 内联 SVG 图标组件 */
  icon: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
  /** 紧凑模式：用于侧栏/内嵌区域 */
  compact?: boolean;
}

/** 空状态：图标 + 说明 + 行动按钮（规范 §8.1） */
export const EmptyState = ({
  icon,
  title,
  description,
  action,
  compact = false
}: EmptyStateProps) => (
  <div
    className={`flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card text-center ${
      compact ? "px-4 py-8" : "px-6 py-16"
    }`}
  >
    <div
      className="flex h-12 w-12 items-center justify-center rounded-full bg-muted text-muted-foreground"
      aria-hidden="true"
    >
      {icon}
    </div>
    <p className="mt-4 text-base font-semibold text-foreground">{title}</p>
    {description && (
      <p className="mt-1.5 max-w-sm text-sm leading-relaxed text-muted-foreground">
        {description}
      </p>
    )}
    {action && <div className="mt-5">{action}</div>}
  </div>
);

/* ---------------------------------------------------------------- 其它 */

/** 加载中的小圆环（用于按钮内，保留原宽度） */
export const Spinner = ({ className = "h-4 w-4" }: { className?: string }) => (
  <svg
    className={`animate-spin ${className}`}
    viewBox="0 0 24 24"
    fill="none"
    aria-hidden="true"
    focusable="false"
  >
    <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity="0.25" strokeWidth="3" />
    <path
      d="M21 12a9 9 0 00-9-9"
      stroke="currentColor"
      strokeWidth="3"
      strokeLinecap="round"
    />
  </svg>
);

/**
 * 区块标题：视觉层级明确，语义上固定为 h2（保持 h1 → h2 → h3 不跳级）。
 * 传 id 时可被外层 <section aria-labelledby> 引用。
 */
export const SectionHeading = ({
  id,
  eyebrow,
  title,
  description,
  action
}: {
  id?: string;
  eyebrow?: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) => (
  <div className="flex flex-wrap items-end justify-between gap-4">
    <div className="min-w-0">
      {eyebrow && (
        <p className="text-xs font-semibold uppercase tracking-wide text-accent">{eyebrow}</p>
      )}
      <h2 id={id} className="mt-1 text-xl font-semibold text-foreground sm:text-2xl">
        {title}
      </h2>
      {description && (
        <p className="mt-1.5 max-w-2xl text-sm leading-relaxed text-muted-foreground">
          {description}
        </p>
      )}
    </div>
    {action}
  </div>
);
