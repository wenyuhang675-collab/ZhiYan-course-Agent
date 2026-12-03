/**
 * 数字人脚本接口：负责从后端获取课程对应的 AI 讲解脚本。
 */
import { apiSlice } from "./apiSlice";

export interface DigitalScriptDto {
  id?: string;
  courseId: string;
  timestamp: number;
  message: string;
  speaker?: string;
  source?: string;
}

const mapDigitalScript = (row: any): DigitalScriptDto => ({
  id: row.id ?? row.script_id,
  courseId: row.courseId ?? row.course_id ?? "",
  timestamp: typeof row.timestamp === "number" ? row.timestamp : Number(row.timestamp ?? 0),
  message: row.message ?? row.content ?? "",
  speaker: row.speaker ?? row.voice ?? "数字人",
  source: row.source ?? undefined
});

export const digitalScriptApi = apiSlice.injectEndpoints({
  endpoints: (builder) => ({
    getDigitalScripts: builder.query<DigitalScriptDto[], { courseId: string } | string>({
      query: (params) => {
        const courseId = typeof params === "string" ? params : params.courseId;
        return { url: "/digital-scripts", params: { courseId } };
      },
      transformResponse: (response: any[]) =>
        Array.isArray(response) ? response.map(mapDigitalScript) : []
    })
  })
});

export const { useGetDigitalScriptsQuery } = digitalScriptApi;
