/**
 * 表格增强件（规范 §8.4 / §9.2）：
 *  - SortHeader   可点击表头（升/降切换 + 箭头，aria-sort）
 *  - HeaderCheckbox 表头全选框（支持 indeterminate 半选）
 *  - BatchBar     选中后出现的批量操作条
 *  - Pagination   数据多时分页
 *  - useSortState 排序状态
 */
import { useEffect, useMemo, useRef, useState } from "react";
import {
  IconChevronLeft,
  IconChevronRight,
  IconSortAsc,
  IconSortDesc,
  IconSortIdle,
} from "./Icons";

export type SortDir = "asc" | "desc";
export type SortState<K extends string> = { key: K; dir: SortDir } | null;

/** 点击表头：无排序 → 升序 → 降序 → 升序… */
export function nextSort<K extends string>(
  cur: SortState<K>,
  key: K
): SortState<K> {
  if (!cur || cur.key !== key) return { key, dir: "asc" };
  return { key, dir: cur.dir === "asc" ? "desc" : "asc" };
}

export function useSortState<K extends string>(initial: SortState<K> = null) {
  const [sort, setSort] = useState<SortState<K>>(initial);
  const toggle = (key: K) => setSort((cur) => nextSort(cur, key));
  return { sort, setSort, toggle };
}

export function SortHeader<K extends string>({
  label,
  field,
  sort,
  onSort,
  className,
  first = false,
}: {
  label: string;
  field: K;
  sort: SortState<K>;
  onSort: (key: K) => void;
  className?: string;
  /** 第一列需要和复选框列配合时传 true，避免 scope 语义丢失 */
  first?: boolean;
}) {
  const active = sort?.key === field;
  const dir = active ? sort.dir : null;
  return (
    <th
      scope="col"
      className={className}
      aria-sort={active ? (dir === "asc" ? "ascending" : "descending") : "none"}
      data-first={first || undefined}
    >
      <button
        type="button"
        className="th-sort"
        onClick={() => onSort(field)}
        title={`按${label}排序`}
      >
        <span>{label}</span>
        {dir === "asc" ? (
          <IconSortAsc size={13} className="sort-arrow" />
        ) : dir === "desc" ? (
          <IconSortDesc size={13} className="sort-arrow" />
        ) : (
          <IconSortIdle size={13} className="sort-arrow-idle" />
        )}
      </button>
    </th>
  );
}

/**
 * 表头全选框。
 * indeterminate 是 DOM 属性，只能通过 ref 设置，React 没有对应的 prop。
 */
export function HeaderCheckbox({
  checked,
  indeterminate,
  onChange,
  label = "全选当前页",
  disabled,
}: {
  checked: boolean;
  indeterminate: boolean;
  onChange: (checked: boolean) => void;
  label?: string;
  disabled?: boolean;
}) {
  const ref = useRef<HTMLInputElement | null>(null);
  useEffect(() => {
    if (ref.current) ref.current.indeterminate = indeterminate && !checked;
  }, [indeterminate, checked]);

  return (
    <input
      ref={ref}
      type="checkbox"
      className="checkbox"
      checked={checked}
      onChange={(e) => onChange(e.target.checked)}
      aria-label={label}
      disabled={disabled}
    />
  );
}

/** 批量操作条：选中 ≥1 项时出现在表格上方。 */
export function BatchBar({
  count,
  onClear,
  children,
}: {
  count: number;
  onClear: () => void;
  children?: React.ReactNode;
}) {
  if (count <= 0) return null;
  return (
    <div className="batch-bar" role="region" aria-label="批量操作">
      <span>
        已选 <span className="batch-count">{count}</span> 项
      </span>
      <span className="hidden h-4 w-px bg-current opacity-25 sm:block" aria-hidden="true" />
      <div className="flex flex-wrap items-center gap-2">{children}</div>
      <button
        type="button"
        onClick={onClear}
        className="btn btn-sm btn-ghost ml-auto"
      >
        取消选择
      </button>
    </div>
  );
}

/** 分页：总数、页码窗口、上一页/下一页。 */
export function Pagination({
  page,
  size,
  total,
  onPage,
  onSize,
  sizeOptions = [10, 20, 50],
}: {
  page: number;
  size: number;
  total: number;
  onPage: (p: number) => void;
  onSize?: (s: number) => void;
  sizeOptions?: number[];
}) {
  const pages = Math.max(1, Math.ceil(total / Math.max(1, size)));
  const current = Math.min(Math.max(1, page), pages);
  const from = total === 0 ? 0 : (current - 1) * size + 1;
  const to = Math.min(current * size, total);

  const windowPages = useMemo(() => pageWindow(current, pages), [current, pages]);

  return (
    <div className="pager">
      <span>
        第 {from}–{to} 项，共 {total} 项
      </span>

      <div className="flex items-center gap-2">
        {onSize && (
          <label className="flex items-center gap-1">
            每页
            <select
              value={size}
              onChange={(e) => onSize(Number(e.target.value))}
              className="select !w-auto !px-2 !py-1 text-xs"
              aria-label="每页显示条数"
            >
              {sizeOptions.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </label>
        )}

        <nav aria-label="分页" className="flex items-center gap-1">
          <button
            type="button"
            className="pager-btn"
            onClick={() => onPage(current - 1)}
            disabled={current <= 1}
            aria-label="上一页"
          >
            <IconChevronLeft size={14} />
          </button>

          {windowPages.map((p, i) =>
            p === "…" ? (
              <span key={`gap-${i}`} className="px-1" aria-hidden="true">
                …
              </span>
            ) : (
              <button
                key={p}
                type="button"
                className={`pager-btn ${p === current ? "is-current" : ""}`}
                onClick={() => onPage(p)}
                aria-label={`第 ${p} 页`}
                aria-current={p === current ? "page" : undefined}
              >
                {p}
              </button>
            )
          )}

          <button
            type="button"
            className="pager-btn"
            onClick={() => onPage(current + 1)}
            disabled={current >= pages}
            aria-label="下一页"
          >
            <IconChevronRight size={14} />
          </button>
        </nav>
      </div>
    </div>
  );
}

/** 页码窗口：首尾固定 + 当前页邻域 + 省略号，最多 7 个格子。 */
function pageWindow(current: number, total: number): Array<number | "…"> {
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1);

  const out: Array<number | "…"> = [1];
  const start = Math.max(2, current - 1);
  const end = Math.min(total - 1, current + 1);

  if (start > 2) out.push("…");
  for (let p = start; p <= end; p++) out.push(p);
  if (end < total - 1) out.push("…");
  out.push(total);
  return out;
}

/** 通用比较器：数字/字符串/日期都能安全比较，null 永远排最后。 */
export function compareValues(a: unknown, b: unknown): number {
  const aNil = a === null || a === undefined || a === "";
  const bNil = b === null || b === undefined || b === "";
  if (aNil && bNil) return 0;
  if (aNil) return 1;
  if (bNil) return -1;

  if (typeof a === "number" && typeof b === "number") return a - b;
  if (typeof a === "boolean" && typeof b === "boolean") {
    return Number(a) - Number(b);
  }
  return String(a).localeCompare(String(b), "zh-CN", { numeric: true });
}
