/**
 * 通用小组件：状态徽章、空状态、错误提示、进度条。
 *
 * 颜色一律走 index.css 里的 design token class（.badge-*），不写裸 Tailwind 色值。
 */
import { IconAlertCircle, IconInbox } from "./Icons";

const STATUS_STYLE: Record<string, string> = {
  QUEUED: "badge-muted",
  RUNNING: "badge-info",
  READY: "badge-success",
  FAILED: "badge-danger",
  CANCELLED: "badge-muted",
};

const STATUS_TEXT: Record<string, string> = {
  QUEUED: "排队中",
  RUNNING: "解析中",
  READY: "已完成",
  FAILED: "失败",
  CANCELLED: "已取消",
};

export function StatusBadge({ status }: { status?: string | null }) {
  if (!status) {
    return <span className="badge badge-muted">未解析</span>;
  }
  const cls = STATUS_STYLE[status] ?? "badge-muted";
  return (
    <span className={`badge ${cls}`}>{STATUS_TEXT[status] ?? status}</span>
  );
}

/**
 * 空状态（规范 §8.1）：图标 + 说明文字 + 可选行动按钮。
 * 只有文字的空状态是无效的 —— 用户不知道该干什么。
 */
export function Empty({
  text = "暂无数据",
  hint,
  action,
  icon,
  /** 嵌在已有卡片里时传 true，避免卡片套卡片出现双边框 */
  flat = false,
}: {
  text?: string;
  hint?: string;
  action?: React.ReactNode;
  icon?: React.ReactNode;
  flat?: boolean;
}) {
  return (
    <div className={flat ? "empty-state" : "card empty-state"}>
      <div className="empty-icon" aria-hidden="true">
        {icon ?? <IconInbox size={26} />}
      </div>
      <p className="empty-text">{text}</p>
      {hint && <p className="empty-hint">{hint}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorBox({ message }: { message: string }) {
  return (
    <div
      role="alert"
      className="flex items-start gap-2 rounded-lg px-4 py-3 text-sm"
      style={{
        border: "1px solid rgba(220, 38, 38, 0.24)",
        background: "var(--color-destructive-soft)",
        color: "var(--color-destructive-strong)",
      }}
    >
      <span className="mt-0.5 shrink-0">
        <IconAlertCircle size={16} />
      </span>
      <span className="min-w-0 break-words">{message}</span>
    </div>
  );
}

/** 提示条（非错误，比如「已保存」或业务说明） */
export function NoticeBox({
  children,
  tone = "info",
}: {
  children: React.ReactNode;
  tone?: "info" | "warning";
}) {
  const style =
    tone === "warning"
      ? {
          border: "1px solid rgba(217, 119, 6, 0.24)",
          background: "var(--color-warning-soft)",
          color: "var(--color-warning-strong)",
        }
      : {
          border: "1px solid rgba(37, 99, 235, 0.22)",
          background: "var(--color-info-soft)",
          color: "var(--color-info-strong)",
        };
  return (
    <div className="rounded-lg px-4 py-3 text-sm" style={style}>
      {children}
    </div>
  );
}

export function ProgressBar({ value }: { value: number }) {
  const pct = Math.round(Math.max(0, Math.min(1, value)) * 100);
  return (
    <div className="flex items-center gap-2">
      <div
        className="meter w-24"
        role="progressbar"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="解析进度"
      >
        <div className="meter-fill" style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs muted">{pct}%</span>
    </div>
  );
}

/** 表单字段错误文案（紧贴输入框，规范 §6） */
export function FieldError({ children }: { children?: React.ReactNode }) {
  if (!children) return null;
  return (
    <div className="field-error" role="alert">
      <IconAlertCircle size={13} />
      {children}
    </div>
  );
}

/**
 * 加载态按钮：loading 时**保留原宽度**（规范 §8.2）。
 *
 * 做法：原 label 用 visibility:hidden 占位，spinner 绝对定位覆盖在上面。
 * 这样按钮宽度完全由原 label 决定，不会因为文案从「创建」变「创建中…」而抖动。
 */
export function LoadingButton({
  loading,
  children,
  className = "btn btn-primary",
  disabled,
  type = "button",
  onClick,
  title,
  ariaLabel,
}: {
  loading: boolean;
  children: React.ReactNode;
  className?: string;
  disabled?: boolean;
  type?: "button" | "submit";
  onClick?: () => void;
  title?: string;
  ariaLabel?: string;
}) {
  return (
    <button
      type={type}
      className={className}
      disabled={disabled || loading}
      onClick={onClick}
      title={title}
      aria-label={ariaLabel}
      aria-busy={loading || undefined}
    >
      <span style={loading ? { visibility: "hidden" } : undefined}>{children}</span>      {loading && (
        <span className="btn-spinner" aria-hidden="true">
          <span className="spinner" />
        </span>
      )}
    </button>
  );
}
