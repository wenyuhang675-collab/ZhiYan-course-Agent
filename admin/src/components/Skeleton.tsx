/**
 * 加载骨架屏（规范 §8.2：骨架屏优于 spinner，保留布局高度避免 CLS）。
 *
 * 三种形态：
 *  - <SkeletonTable /> 表格列表
 *  - <SkeletonCards /> 卡片列表（审核页）
 *  - <SkeletonBlock /> 任意占位
 */

export function SkeletonBlock({
  width,
  height = 14,
  className = "",
}: {
  width?: number | string;
  height?: number | string;
  className?: string;
}) {
  return (
    <div
      className={`skeleton ${className}`}
      style={{ width: width ?? "100%", height }}
      aria-hidden="true"
    />
  );
}

/** 表格骨架屏：默认 6 行，列宽用比例近似真实表格，加载完不跳动。 */
export function SkeletonTable({
  rows = 6,
  cols = 5,
}: {
  rows?: number;
  cols?: number;
}) {
  const widths = ["42%", "20%", "16%", "14%", "10%", "12%", "12%"];
  return (
    <div
      className="table-wrap"
      role="status"
      aria-live="polite"
      aria-label="加载中"
    >
      <table className="data-table">
        <thead>
          <tr>
            {Array.from({ length: cols }).map((_, i) => (
              <th key={i} scope="col">
                <SkeletonBlock width={widths[i % widths.length]} height={12} />
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Array.from({ length: rows }).map((_, r) => (
            <tr key={r}>
              {Array.from({ length: cols }).map((_, c) => (
                <td key={c}>
                  <SkeletonBlock
                    width={widths[(c + r) % widths.length]}
                    height={12}
                  />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** 卡片骨架屏（审核列表这类一条一卡的布局）。 */
export function SkeletonCards({ rows = 4 }: { rows?: number }) {
  return (
    <div className="space-y-2" role="status" aria-live="polite" aria-label="加载中">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="card p-4">
          <div className="flex items-start justify-between gap-4">
            <div className="min-w-0 flex-1 space-y-2">
              <SkeletonBlock width="38%" height={14} />
              <SkeletonBlock width="60%" height={11} />
            </div>
            <div className="flex gap-2">
              <SkeletonBlock width={56} height={28} />
              <SkeletonBlock width={56} height={28} />
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

/** KPI 卡片骨架屏（仪表盘顶部）。 */
export function SkeletonKpi({ cols = 4 }: { cols?: number }) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {Array.from({ length: cols }).map((_, i) => (
        <div key={i} className="kpi-card">
          <div className="flex items-center justify-between">
            <SkeletonBlock width={70} height={12} />
            <SkeletonBlock width={34} height={34} />
          </div>
          <SkeletonBlock width={90} height={28} />
          <SkeletonBlock width={110} height={12} />
        </div>
      ))}
    </div>
  );
}
