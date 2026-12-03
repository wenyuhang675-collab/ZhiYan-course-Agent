import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { courseApi, groupApi } from "../services/api";
import type { CourseGroup } from "../types";

/** 新建课程并上传视频。
 *
 * 流程：填标题 -> 选大课程 -> 选文件 -> 创建课程 -> 上传 -> 跳详情页
 *
 * 为什么合并成一步：分两步做（先建课再上传）要多跳一次页面，
 * 且建完课忘记传视频会导致课程处于「无视频」状态，后台概览里显示为待解析。
 */
export default function NewCoursePage() {
  const nav = useNavigate();
  const [groups, setGroups] = useState<CourseGroup[]>([]);
  const [title, setTitle] = useState("");
  const [groupId, setGroupId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [stage, setStage] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    groupApi.list().then(setGroups).catch(() => setGroups([]));
  }, []);

  async function submit() {
    if (!title.trim()) {
      setErr("请填写课程标题");
      return;
    }
    if (!file) {
      setErr("请选择视频文件");
      return;
    }
    // 提前校验大小，避免传到一半失败
    if (file.size > 105 * 1024 * 1024) {
      setErr(
        `文件 ${(file.size / 1024 / 1024).toFixed(1)}MB 超过上限 105MB` +
          "（DashScope 单文件限制 100MB）"
      );
      return;
    }

    setBusy(true);
    setErr("");
    try {
      setStage("创建课程…");
      const course = await courseApi.create({
        title: title.trim(),
        group_id: groupId || undefined,
      });

      setStage(`上传视频（${(file.size / 1024 / 1024).toFixed(0)}MB）…`);
      const form = new FormData();
      form.append("file", file);

      const token = localStorage.getItem("zhiyan_admin_token");
      const resp = await fetch(
        `/api/admin/courses/${course.id}/upload`,
        {
          method: "POST",
          headers: token ? { Authorization: `Bearer ${token}` } : {},
          body: form,
        }
      );
      if (!resp.ok) {
        const msg = await resp.text();
        let parsed = msg;
        try {
          parsed = JSON.parse(msg).message ?? msg;
        } catch {
          /* keep raw */
        }
        throw new Error(parsed);
      }

      setStage("完成，跳转详情页…");
      nav(`/courses/${course.id}`, { replace: true });
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "操作失败");
      setStage("");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="max-w-xl">
      <h1 className="text-2xl font-semibold text-gray-900">新建课程</h1>
      <p className="mt-1 text-sm text-gray-500">
        创建课程并上传视频。一个视频只能绑定一门课，避免重复解析覆盖。
      </p>

      {err && (
        <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {err}
        </div>
      )}

      <div className="mt-6 space-y-4 rounded-lg border border-gray-200 bg-white p-5">
        <div>
          <label className="block text-sm text-gray-700 mb-1">
            课程标题 <span className="text-red-500">*</span>
          </label>
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="如：2.3.1 同步与互斥的基本概念"
            disabled={busy}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none focus:border-blue-500 disabled:bg-gray-50"
          />
        </div>

        <div>
          <label className="block text-sm text-gray-700 mb-1">大课程（可选）</label>
          <select
            value={groupId}
            onChange={(e) => setGroupId(e.target.value)}
            disabled={busy}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none focus:border-blue-500 disabled:bg-gray-50"
          >
            <option value="">未分类</option>
            {groups.map((g) => (
              <option key={g.id} value={g.id}>
                {g.title}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-sm text-gray-700 mb-1">
            视频文件 <span className="text-red-500">*</span>
          </label>
          <input
            type="file"
            accept="video/mp4,video/x-matroska,video/quicktime,video/webm"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            disabled={busy}
            className="w-full text-sm text-gray-600 file:mr-3 file:rounded-lg file:border-0 file:bg-blue-50 file:px-3 file:py-2 file:text-sm file:text-blue-700 hover:file:bg-blue-100"
          />
          {file && (
            <div className="mt-1 text-xs text-gray-500">
              {(file.size / 1024 / 1024).toFixed(1)} MB
              {file.size > 105 * 1024 * 1024 && (
                <span className="ml-2 text-red-600">超过 105MB 上限</span>
              )}
            </div>
          )}
          <div className="mt-1 text-xs text-gray-400">
            支持 mp4 / mkv / mov / webm，单个不超过 105MB
          </div>
        </div>

        {stage && (
          <div className="rounded bg-blue-50 px-3 py-2 text-sm text-blue-700">
            {stage}
          </div>
        )}

        <button
          onClick={submit}
          disabled={busy}
          className="w-full rounded-lg bg-blue-600 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-60"
        >
          {busy ? "处理中…" : "创建并上传"}
        </button>
      </div>
    </div>
  );
}
