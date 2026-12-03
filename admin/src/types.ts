/**
 * 后台管理类型定义。
 *
 * 注意：Spring 侧全局 Jackson 配的是 SNAKE_CASE，
 * 所以字段名一律用 snake_case，与后端返回保持一致。
 */

export interface CourseGroup {
  id: string;
  title: string;
  description: string | null;
  cover_url: string | null;
  sort_order: number;
  created_at: string;
  updated_at: string;
  course_count?: number;
  node_count?: number;
}

export interface SectionInfo {
  id: string;
  title: string;
  video_url: string;
  duration: number;
  order_index: number;
}

export interface ParseInfo {
  job_id: string;
  status: "QUEUED" | "RUNNING" | "READY" | "FAILED" | "CANCELLED";
  progress: number;
  stage: string | null;
  node_count: number;
  error: string | null;
  version: number;
  started_at: string | null;
  finished_at: string | null;
}

export interface AdminCourse {
  id: string;
  code: string;
  group_id: string | null;
  group_title: string | null;
  title: string;
  description: string;
  cover_url: string;
  category: string;
  level: string;
  teacher: string;
  sort_order: number;
  created_at: string;
  updated_at: string;

  // 审核（2026-12-03）
  review_status?: ReviewStatus;
  review_status_label?: string;
  review_note?: string | null;
  owner_id?: string | null;
  reviewed_at?: string | null;
  can_parse?: boolean;

  sections?: SectionInfo[];
  last_parse?: ParseInfo | null;
}

export interface ParseJobDetail {
  id: string;
  courseId: string;
  sectionId: string | null;
  assetId: string | null;
  status: string;
  progress: number;
  stage: string | null;
  nodeCount: number;
  error: string | null;
  version: number;
  startedAt: string | null;
  finishedAt: string | null;
  createdAt: string;
}

export interface JobStats {
  queued: number;
  running: number;
  ready: number;
  failed: number;
  cancelled: number;
}

export interface PageResult<T> {
  total: number;
  page: number;
  size: number;
  items: T[];
}

// ---------------------------------------------------------------- 用户与角色（2026-12-03）

export type UserRole = "ADMIN" | "OPERATOR" | "EDITOR";

export interface AdminUser {
  id: string;
  email: string;
  nickname: string | null;
  role: UserRole;
  role_label: string;
  created_at: string;
  course_count?: number;
}

export interface UserRoleStats {
  admin: number;
  operator: number;
  editor: number;
  total: number;
}

// ---------------------------------------------------------------- 审核（2026-12-03）

export type ReviewStatus = "PENDING" | "APPROVED" | "REJECTED" | "OFFLINE";

export interface ReviewItem {
  id: string;
  code: string;
  title: string;
  group_id: string;
  review_status: ReviewStatus;
  review_note: string;
  owner_id: string;
  created_at: string;
  reviewed_at: string;
}

export interface ReviewCounts {
  pending: number;
  approved: number;
  rejected: number;
  offline: number;
  total: number;
}
