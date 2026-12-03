import { ROLE_LABEL } from "../services/auth";

/** 角色徽章 */
export function RoleBadge({ role }: { role?: string | null }) {
  if (!role) return null;
  const r = role.toUpperCase();
  const cls =
    r === "ADMIN"
      ? "bg-purple-100 text-purple-700"
      : r === "OPERATOR"
        ? "bg-blue-100 text-blue-700"
        : "bg-gray-100 text-gray-700";
  return (
    <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${cls}`}>
      {ROLE_LABEL[r] ?? r}
    </span>
  );
}

/** 审核状态徽章 */
export function ReviewBadge({ status }: { status?: string | null }) {
  if (!status) {
    return <span className="text-xs text-gray-400">未知</span>;
  }
  const map: Record<string, [string, string]> = {
    PENDING: ["bg-amber-100 text-amber-700", "待审核"],
    APPROVED: ["bg-green-100 text-green-700", "已通过"],
    REJECTED: ["bg-red-100 text-red-700", "已驳回"],
    OFFLINE: ["bg-gray-100 text-gray-600", "已下架"],
  };
  const [cls, label] = map[status] ?? ["bg-gray-100 text-gray-700", status];
  return (
    <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${cls}`}>
      {label}
    </span>
  );
}
