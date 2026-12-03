/** 通用小组件：状态徽章、空状态、加载中、确认弹窗提示。 */

const STATUS_STYLE: Record<string, string> = {
  QUEUED: "bg-gray-100 text-gray-700",
  RUNNING: "bg-blue-100 text-blue-700",
  READY: "bg-green-100 text-green-700",
  FAILED: "bg-red-100 text-red-700",
  CANCELLED: "bg-gray-100 text-gray-500",
};

const STATUS_TEXT: Record<string, string> = {
  QUEUED: "排队中",
  RUNNING: "解析中",
  READY: "已完成",
  FAILED: "失败",
  CANCELLED: "已取消",
};

export function StatusBadge({ status }: { status?: string | null }) {
  if (!status) return <span className="text-gray-400 text-sm">未解析</span>;
  const cls = STATUS_STYLE[status] ?? "bg-gray-100 text-gray-700";
  return (
    <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${cls}`}>
      {STATUS_TEXT[status] ?? status}
    </span>
  );
}

export function Empty({ text = "暂无数据" }: { text?: string }) {
  return (
    <div className="py-16 text-center text-sm text-gray-400">{text}</div>
  );
}

export function Loading({ text = "加载中…" }: { text?: string }) {
  return <div className="py-16 text-center text-sm text-gray-400">{text}</div>;
}

export function ErrorBox({ message }: { message: string }) {
  return (
    <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
      {message}
    </div>
  );
}

export function ProgressBar({ value }: { value: number }) {
  const pct = Math.round(Math.max(0, Math.min(1, value)) * 100);
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-24 overflow-hidden rounded bg-gray-200">
        <div
          className="h-full rounded bg-blue-500 transition-all"
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-xs text-gray-500">{pct}%</span>
    </div>
  );
}
