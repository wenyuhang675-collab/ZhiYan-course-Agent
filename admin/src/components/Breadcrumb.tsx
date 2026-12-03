/**
 * 面包屑（规范 §8.3）。
 *
 * 规则：
 *  1. 层级 3+ 才显示（首页 / 课程 / 详情 → 3 层）
 *  2. 最后一项是当前页，不可点击，且带 aria-current="page"
 *  3. 分隔符 aria-hidden，不进入无障碍树
 */
import { Link } from "react-router-dom";

export type Crumb = {
  label: string;
  /** 不传 = 当前页（不可点击） */
  to?: string;
};

export default function Breadcrumb({ items }: { items: Crumb[] }) {
  // 层级不足 3 层时按规范不渲染
  if (items.length < 3) return null;

  return (
    <nav aria-label="面包屑" className="breadcrumb">
      <ol className="flex flex-wrap items-center gap-2">
        {items.map((item, i) => {
          const last = i === items.length - 1;
          return (
            <li key={`${item.label}-${i}`} className="flex items-center gap-2">
              {i > 0 && <span aria-hidden="true">/</span>}
              {/*
                只有最后一项才算「当前页」：加 aria-current 并且不可点击。
                中间层没有 to 时降级为纯文本（不可点击），但仍不是当前页 ——
                否则屏幕阅读器会读出两个当前项。
              */}
              {last ? (
                <span aria-current="page">{item.label}</span>
              ) : item.to ? (
                <Link to={item.to}>{item.label}</Link>
              ) : (
                <span>{item.label}</span>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
