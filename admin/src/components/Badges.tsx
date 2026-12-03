import { ROLE_LABEL } from "../services/auth";

/** 角色徽章 */
export function RoleBadge({ role }: { role?: string | null }) {
  if (!role) return null;
  const r = role.toUpperCase();
  const cls =
    r === "ADMIN" ? "badge-info" : r === "OPERATOR" ? "badge-success" : "badge-muted";
  return <span className={`badge ${cls}`}>{ROLE_LABEL[r] ?? r}</span>;
}

const REVIEW_MAP: Record<string, [string, string]> = {
  PENDING: ["badge-warning", "待审核"],
  APPROVED: ["badge-success", "已通过"],
  REJECTED: ["badge-danger", "已驳回"],
  OFFLINE: ["badge-muted", "已下架"],
};

/** 审核状态徽章 */
export function ReviewBadge({ status }: { status?: string | null }) {
  if (!status) return <span className="badge badge-muted">未知</span>;
  const [cls, label] = REVIEW_MAP[status] ?? ["badge-muted", status];
  return <span className={`badge ${cls}`}>{label}</span>;
}

export const REVIEW_LABEL: Record<string, string> = {
  PENDING: "待审核",
  APPROVED: "已通过",
  REJECTED: "已驳回",
  OFFLINE: "已下架",
};
