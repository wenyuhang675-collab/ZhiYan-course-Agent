/**
 * 后台 API 封装。
 *
 * 与 backend-java 的 AdminCourseGroupController / AdminCourseController /
 * AdminParseController 一一对应。
 */
import { http } from "./http";
import type {
  AdminCourse,
  CourseGroup,
  JobStats,
  PageResult,
  ParseJobDetail,
} from "../types";

// ---------------------------------------------------------------- 大课程

export const groupApi = {
  list: () => http.get<CourseGroup[]>("/api/admin/groups"),
  get: (id: string) => http.get<CourseGroup>(`/api/admin/groups/${id}`),
  create: (body: { title: string; description?: string; sort_order?: number }) =>
    http.post<CourseGroup>("/api/admin/groups", body),
  update: (
    id: string,
    body: { title: string; description?: string; sort_order?: number }
  ) => http.put<CourseGroup>(`/api/admin/groups/${id}`, body),
  remove: (id: string) => http.del<void>(`/api/admin/groups/${id}`),
};

// ---------------------------------------------------------------- 课程

export const courseApi = {
  list: (groupId?: string) =>
    http.get<AdminCourse[]>(
      groupId ? `/api/admin/courses?groupId=${groupId}` : "/api/admin/courses"
    ),
  get: (id: string) => http.get<AdminCourse>(`/api/admin/courses/${id}`),
  create: (body: {
    title: string;
    group_id?: string;
    code?: string;
    description?: string;
    teacher?: string;
    category?: string;
  }) => http.post<AdminCourse>("/api/admin/courses", body),
  update: (id: string, body: Record<string, unknown>) =>
    http.put<AdminCourse>(`/api/admin/courses/${id}`, body),
  remove: (id: string) => http.del<void>(`/api/admin/courses/${id}`),
  /** 绑定视频到小节（视频 URL 全局唯一） */
  bindVideo: (courseId: string, sectionId: string, videoUrl: string, duration = 0) =>
    http.post<void>(
      `/api/admin/courses/${courseId}/sections/${sectionId}/video`,
      { videoUrl, duration }
    ),
};

// ---------------------------------------------------------------- 解析

export const parseApi = {
  /**
   * 触发解析。
   *
   * 会被三道闸门拦截（返回 409）：
   *  1. 该课程已有任务在跑
   *  2. 视频已解析过且未 force
   *  3. expectedVersion 与当前版本不符
   */
  start: (
    courseId: string,
    body: { force?: boolean; expectedVersion?: number; sectionId?: string }
  ) => http.post<{ jobId: string; status: string; version: number; message: string }>(
    `/api/admin/courses/${courseId}/parse`,
    body
  ),

  job: (jobId: string) => http.get<ParseJobDetail>(`/api/admin/jobs/${jobId}`),
  cancel: (jobId: string) =>
    http.post<ParseJobDetail>(`/api/admin/jobs/${jobId}/cancel`),
  list: (page = 0, size = 20, status?: string) => {
    const q = new URLSearchParams({ page: String(page), size: String(size) });
    if (status) q.set("status", status);
    return http.get<PageResult<ParseJobDetail>>(`/api/admin/jobs?${q}`);
  },
  stats: () => http.get<JobStats>("/api/admin/jobs/stats"),
};

// ---------------------------------------------------------------- 知识点

export const nodeApi = {
  /** 课程的知识点列表（含图示关系） */
  list: (courseId: string) =>
    http.get<{
      course_id: string;
      title?: string;
      duration?: number;
      node_count: number;
      nodes: Array<{
        index: number;
        id: string;
        start: number;
        end: number;
        duration: number;
        title: string;
        key_point_count: number;
        merged_count: number;
        ocr_confidence: number;
        visual_relations: string;
      }>;
    }>(`/api/admin/courses/${courseId}/nodes`),

  /** 单个知识点完整内容 */
  get: (courseId: string, index: number) =>
    http.get<Record<string, unknown>>(
      `/api/admin/courses/${courseId}/nodes/${index}`
    ),

  /**
   * 人工校对知识点。
   *
   * 只允许改 4 个字段：title / summary / key_points / visual_relations。
   * 时间轴（start/end）不允许改 —— 改了播放器会跳错位置。
   */
  patch: (
    courseId: string,
    index: number,
    patch: {
      title?: string;
      summary?: string;
      key_points?: string[];
      visual_relations?: string;
    }
  ) =>
    http.patch<{ node: Record<string, unknown>; index_warning?: string }>(
      `/api/admin/courses/${courseId}/nodes/${index}`,
      patch
    ),
};

// ---------------------------------------------------------------- 认证

export const authApi = {
  login: (email: string, password: string) =>
    http.post<AuthResult>("/api/auth/login", { email, password }),
  register: (email: string, password: string, nickname?: string) =>
    http.post<AuthResult>("/api/auth/register", { email, password, nickname }),
};

/** 登录/注册返回。注意后端 SNAKE_CASE，字段是 user_id 不是 userId。 */
export interface AuthResult {
  token: string;
  user_id: string;
  email: string;
  nickname: string | null;
  role: string;
}
