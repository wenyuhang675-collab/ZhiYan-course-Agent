/**
 * 视频资产 API：个人上传视频的维护接口。
 *
 * 状态机：UPLOADED → ANALYZING → READY / FAILED
 * 解析在后台进行，前端通过 /status 轮询获取进度。
 */

export interface VideoAsset {
  id: string;
  owner_user_id: string;
  course_id: string | null;
  title: string;
  slug: string | null;
  source_type: string;
  original_path: string | null;
  duration: number;
  size_bytes: number;
  file_hash: string | null;
  content_kind: string;
  kind_confidence: number;
  kind_reason: string | null;
  status: "UPLOADED" | "ANALYZING" | "READY" | "FAILED";
  status_label: string;
  stage: string | null;
  stage_label: string;
  stage_detail?: string | null;
  progress: number;
  eta_seconds?: number | null;
  error_message: string | null;
  node_count: number;
  created_at: number;
  updated_at: number;
}

export interface AssetStatus {
  id: string;
  status: VideoAsset["status"];
  status_label: string;
  stage: string | null;
  stage_label: string;
  stage_detail?: string | null;
  progress: number;
  eta_seconds?: number | null;
  node_count: number;
  error_message: string | null;
  content_kind: string;
  kind_confidence: number;
}

const BASE = "/api/assets";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let resp: Response;
  try {
    resp = await fetch(path, init);
  } catch {
    throw new Error("知识服务未启动，请确认后端(8000)正在运行");
  }
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const body = (await resp.json()) as { detail?: string; message?: string };
      detail = body.detail || body.message || detail;
    } catch {
      /* 非 JSON */
    }
    throw new Error(detail);
  }
  return (await resp.json()) as T;
}

/** 把字节数格式化成可读大小 */
export function fmtSize(bytes: number): string {
  if (!bytes) return "—";
  const mb = bytes / 1024 / 1024;
  if (mb >= 1024) return `${(mb / 1024).toFixed(1)} GB`;
  return `${mb.toFixed(1)} MB`;
}

/** 把秒数格式化成 mm:ss 或 hh:mm:ss */
export function fmtDur(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds || 0));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  if (h > 0) return `${h}:${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}`;
  return `${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}`;
}

/** 把剩余秒数格式化成「预计还需 X」 */
export function fmtEta(seconds: number | null | undefined): string {
  if (seconds == null) return "";
  if (seconds < 30) return "即将完成";
  const m = Math.round(seconds / 60);
  return m <= 1 ? "预计还需 1 分钟内" : `预计还需约 ${m} 分钟`;
}

export const assetApi = {
  list: (userId = "admin", status?: string) => {
    const params = new URLSearchParams({ user_id: userId });
    if (status) params.set("status", status);
    return request<{ total: number; assets: VideoAsset[]; stats: { total: number; by_status: Record<string, number> } }>(
      `${BASE}?${params}`
    );
  },

  /** 已解析过（有知识库）的课程 UUID，用于在课程列表里打「已解析」标记 */
  parsedCourses: () =>
    request<{
      total: number;
      courses: {
        course_id: string;
        title: string;
        node_count: number;
        duration: number;
        source_path: string;
      }[];
    }>(`${BASE}/parsed-courses`),

  upload: (
    file: File,
    opts: { courseId: string; title?: string; userId?: string; autoAnalyze?: boolean }
  ) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("course_id", opts.courseId);
    fd.append("title", opts.title ?? file.name.replace(/\.[^.]+$/, ""));
    fd.append("user_id", opts.userId ?? "admin");
    fd.append("auto_analyze", String(opts.autoAnalyze ?? true));
    return request<VideoAsset & { uploaded_bytes: number; dedup: boolean }>(`${BASE}/upload`, {
      method: "POST",
      body: fd
    });
  },

  status: (id: string, userId: string) =>
    request<AssetStatus>(`${BASE}/${encodeURIComponent(id)}/status?user_id=${encodeURIComponent(userId)}`),

  detail: (id: string, userId: string) =>
    request<VideoAsset>(`${BASE}/${encodeURIComponent(id)}?user_id=${encodeURIComponent(userId)}`),

  analyze: (id: string, userId: string) =>
    request<{ id: string; message: string }>(
      `${BASE}/${encodeURIComponent(id)}/analyze?user_id=${encodeURIComponent(userId)}`,
      { method: "POST" }
    ),

  remove: (id: string, userId: string) =>
    request<{ deleted: string }>(
      `${BASE}/${encodeURIComponent(id)}?user_id=${encodeURIComponent(userId)}`,
      { method: "DELETE" }
    )
};
