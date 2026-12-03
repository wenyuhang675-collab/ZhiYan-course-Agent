import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import Layout from "../components/Layout";
import {
  ErrorBox,
  Loading,
  ProgressBar,
  StatusBadge,
} from "../components/Ui";
import { courseApi, nodeApi, parseApi } from "../services/api";
import { ConflictError } from "../services/http";
import { can, currentRole } from "../services/auth";
import type { AdminCourse, ParseInfo } from "../types";

type NodeItem = {
  index: number;
  start: number;
  end: number;
  duration: number;
  title: string;
  key_point_count: number;
  visual_relations: string;
};

export default function CourseDetailPage() {
  const { id = "" } = useParams();
  const [course, setCourse] = useState<AdminCourse | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [force, setForce] = useState(false);
  const [nodes, setNodes] = useState<NodeItem[]>([]);
  // 知识点校对状态（2026-12-03）
  const [editing, setEditing] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editSummary, setEditSummary] = useState("");
  const [editVr, setEditVr] = useState("");
  const [saving, setSaving] = useState(false);
  /** 运营/管理员才能改知识点（后端也会拦，这只是按钮显隐） */
  const canEditNode = can(currentRole(), "review");
  const timer = useRef<number | null>(null);

  const reload = useCallback(async () => {
    try {
      const c = await courseApi.get(id);
      setCourse(c);
      setErr("");
      // 解析完成时加载知识点
      if (c.last_parse?.status === "READY") {
        try {
          const r = await nodeApi.list(id);
          setNodes(r.nodes ?? []);
        } catch {
          setNodes([]);
        }
      } else {
        setNodes([]);
      }
      return c;
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "加载失败");
      return null;
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void reload();
  }, [reload]);

  // 有运行中的任务时轮询
  useEffect(() => {
    const lp = course?.last_parse;
    const active = lp?.status === "QUEUED" || lp?.status === "RUNNING";

    if (timer.current) {
      window.clearInterval(timer.current);
      timer.current = null;
    }
    if (!active) return;

    timer.current = window.setInterval(() => {
      void reload();
    }, 2000);

    return () => {
      if (timer.current) {
        window.clearInterval(timer.current);
        timer.current = null;
      }
    };
  }, [course?.last_parse?.status, reload]);

  async function startParse() {
    if (!course) return;
    const lp = course.last_parse;
    const willOverwrite = lp?.status === "READY";

    if (willOverwrite && !force) {
      setErr(
        "该课程已有解析结果。勾选「强制重新解析」后才能覆盖，避免误删已有知识点。"
      );
      return;
    }
    if (
      willOverwrite &&
      force &&
      !confirm(
        `确定重新解析「${course.title}」？\n\n` +
          `当前已有 ${lp?.node_count ?? 0} 个知识点，重新解析会先清空再写入。\n` +
          `本次调用约消耗 ¥0.25。`
      )
    ) {
      return;
    }

    setBusy(true);
    setErr("");
    setNotice("");
    try {
      const r = await parseApi.start(course.id, {
        force,
        expectedVersion: lp?.version,
      });
      setNotice(r.message);
      await reload();
    } catch (ex) {
      if (ex instanceof ConflictError) {
        setErr(ex.message);
      } else {
        setErr(ex instanceof Error ? ex.message : "触发失败");
      }
    } finally {
      setBusy(false);
    }
  }

  async function cancelJob() {
    const lp = course?.last_parse;
    if (!lp) return;
    try {
      await parseApi.cancel(lp.job_id);
      await reload();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "取消失败");
    }
  }

  /** 开始编辑某个知识点 */
  function startEdit(n: NodeItem) {
    setEditing(n.index);
    setEditTitle(n.title);
    setEditSummary("");
    setEditVr(n.visual_relations);
    setErr("");
  }

  /**
   * 保存校对。
   *
   * 只提交真正改过的字段 —— 没改的不传，避免无谓的索引重建。
   */
  async function saveEdit(index: number) {
    const cur = nodes.find((x) => x.index === index);
    if (!cur) return;

    const patch: {
      title?: string;
      summary?: string;
      visual_relations?: string;
    } = {};
    if (editTitle.trim() && editTitle.trim() !== cur.title) {
      patch.title = editTitle.trim();
    }
    if (editVr.trim() !== cur.visual_relations) {
      patch.visual_relations = editVr.trim();
    }
    if (editSummary.trim()) {
      patch.summary = editSummary.trim();
    }

    if (Object.keys(patch).length === 0) {
      setEditing(null);
      return;
    }

    setSaving(true);
    setErr("");
    try {
      await nodeApi.patch(id, index, patch);
      setEditing(null);
      setNotice(`已保存知识点 #${index} 的修改`);
      await reload();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <Layout><Loading /></Layout>;
  if (!course) {
    return (
      <Layout>
        <ErrorBox message={err || "课程不存在"} />
        <Link to="/courses" className="mt-4 inline-block text-sm text-blue-600">
          ← 返回课程列表
        </Link>
      </Layout>
    );
  }

  const lp: ParseInfo | null | undefined = course.last_parse;
  const running = lp?.status === "QUEUED" || lp?.status === "RUNNING";
  const hasVideo = (course.sections ?? []).some((s) => s.video_url);

  return (
    <Layout>
      <Link to="/courses" className="text-sm text-gray-500 hover:text-gray-700">
        ← 课程列表
      </Link>

      <div className="mt-2 flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-gray-900">{course.title}</h1>
          <div className="mt-1 flex items-center gap-3 text-sm text-gray-500">
            <span className="font-mono text-xs">{course.code}</span>
            <span>·</span>
            <span>{course.group_title ?? "未分类"}</span>
          </div>
        </div>
        <StatusBadge status={lp?.status} />
      </div>

      {err && <div className="mt-4"><ErrorBox message={err} /></div>}
      {notice && (
        <div className="mt-4 rounded-lg border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-700">
          {notice}
        </div>
      )}

      {/* 解析控制 */}
      <div className="mt-6 rounded-lg border border-gray-200 bg-white p-5">
        <div className="text-sm font-medium text-gray-700">解析</div>

        {running && lp && (
          <div className="mt-3">
            <div className="flex items-center gap-3 text-sm text-gray-600">
              <ProgressBar value={lp.progress} />
              <span>{lp.stage || "处理中"}</span>
            </div>
            <button
              onClick={cancelJob}
              className="mt-3 rounded-lg border border-gray-300 px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50"
            >
              取消任务
            </button>
          </div>
        )}

        {!running && (
          <div className="mt-3 space-y-3">
            {!hasVideo && (
              <div className="rounded bg-amber-50 px-3 py-2 text-sm text-amber-700">
                该课程还没有绑定视频。请先在下方小节里上传或绑定视频，再触发解析。
              </div>
            )}
            {lp?.status === "READY" && (
              <div className="text-sm text-gray-600">
                已于 {fmtTime(lp.finished_at)} 解析完成，产出{" "}
                <span className="font-medium">{lp.node_count}</span> 个知识点。
              </div>
            )}
            {lp?.status === "FAILED" && (
              <div className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">
                上次解析失败：{lp.error || "未知原因"}
              </div>
            )}

            <label className="flex items-center gap-2 text-sm text-gray-700">
              <input
                type="checkbox"
                checked={force}
                onChange={(e) => setForce(e.target.checked)}
                className="h-4 w-4"
              />
              强制重新解析（会覆盖已有知识点）
            </label>

            <div className="text-xs text-gray-400">
              预估：约 47 秒 / 约 ¥0.25（云端多模态，失败不回退本地）
            </div>

            <button
              onClick={startParse}
              disabled={busy || !hasVideo}
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {busy ? "提交中…" : "开始解析"}
            </button>
          </div>
        )}
      </div>

      {/* 小节 */}
      <div className="mt-6">
        <h2 className="mb-3 text-base font-medium text-gray-800">小节与视频</h2>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th className="w-16">序号</th>
                <th>标题</th>
                <th>视频</th>
                <th className="w-24">时长</th>
              </tr>
            </thead>
            <tbody>
              {(course.sections ?? []).map((s) => (
                <tr key={s.id}>
                  <td className="text-gray-500">{s.order_index}</td>
                  <td>{s.title}</td>
                  <td className="font-mono text-xs text-gray-600">
                    {s.video_url ? (
                      s.video_url
                    ) : (
                      <span className="text-amber-600">未绑定</span>
                    )}
                  </td>
                  <td className="text-gray-600">
                    {s.duration ? `${Math.round(s.duration)}s` : "—"}
                  </td>
                </tr>
              ))}
              {(course.sections ?? []).length === 0 && (
                <tr>
                  <td colSpan={4} className="py-8 text-center text-gray-400">
                    没有小节
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
      {/* 知识点 */}
      {nodes.length > 0 && (
        <div className="mt-6">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-base font-medium text-gray-800">
              知识点（{nodes.length}）
            </h2>
            <span className="text-xs text-gray-400">
              图示关系 {nodes.filter((n) => n.visual_relations).length}/{nodes.length}
              　·　本地 OCR 无法产出图示关系
            </span>
          </div>
          <div className="space-y-2">
            {nodes.map((n) => (
              <div
                key={n.index}
                className="rounded-lg border border-gray-200 bg-white px-4 py-3"
              >
                {editing === n.index ? (
                  /* ---------- 编辑态 ---------- */
                  <div className="space-y-2">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs text-gray-400">
                        #{n.index}
                      </span>
                      <span className="text-xs text-gray-500">
                        {fmtSec(n.start)} – {fmtSec(n.end)}
                        <span className="ml-1 text-gray-400">（时间轴不可改）</span>
                      </span>
                    </div>
                    <input
                      value={editTitle}
                      onChange={(e) => setEditTitle(e.target.value)}
                      placeholder="标题"
                      className="w-full rounded border border-gray-300 px-2 py-1.5 text-sm outline-none focus:border-blue-500"
                    />
                    <input
                      value={editVr}
                      onChange={(e) => setEditVr(e.target.value)}
                      placeholder="图示关系"
                      className="w-full rounded border border-gray-300 px-2 py-1.5 text-sm outline-none focus:border-blue-500"
                    />
                    <textarea
                      value={editSummary}
                      onChange={(e) => setEditSummary(e.target.value)}
                      placeholder="总结（留空则不修改）"
                      rows={2}
                      className="w-full rounded border border-gray-300 px-2 py-1.5 text-sm outline-none focus:border-blue-500"
                    />
                    <div className="flex gap-2">
                      <button
                        onClick={() => saveEdit(n.index)}
                        disabled={saving}
                        className="rounded bg-blue-600 px-3 py-1 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                      >
                        {saving ? "保存中…" : "保存"}
                      </button>
                      <button
                        onClick={() => setEditing(null)}
                        className="rounded border border-gray-300 px-3 py-1 text-xs text-gray-700 hover:bg-gray-50"
                      >
                        取消
                      </button>
                    </div>
                  </div>
                ) : (
                  /* ---------- 展示态 ---------- */
                  <>
                    <div className="flex items-baseline gap-3">
                      <span className="font-mono text-xs text-gray-400">
                        #{n.index}
                      </span>
                      <span className="font-medium text-gray-900">{n.title}</span>
                      <span className="ml-auto font-mono text-xs text-gray-400">
                        {fmtSec(n.start)} – {fmtSec(n.end)}
                      </span>
                      {canEditNode && (
                        <button
                          onClick={() => startEdit(n)}
                          className="text-xs text-blue-600 hover:underline"
                        >
                          校对
                        </button>
                      )}
                    </div>
                    {n.visual_relations ? (
                      <div className="mt-1.5 text-xs text-gray-600">
                        <span className="mr-1 rounded bg-purple-50 px-1.5 py-0.5 text-purple-700">
                          图示
                        </span>
                        {n.visual_relations}
                      </div>
                    ) : (
                      <div className="mt-1.5 text-xs text-gray-400">
                        <span className="mr-1 rounded bg-gray-50 px-1.5 py-0.5">
                          图示
                        </span>
                        无（该页无可识别的图示关系）
                      </div>
                    )}
                  </>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </Layout>
  );
}

function fmtSec(s: number): string {
  const m = Math.floor(s / 60);
  const sec = Math.round(s % 60);
  return `${m}:${String(sec).padStart(2, "0")}`;
}

function fmtTime(s: string | null | undefined): string {
  if (!s) return "—";
  try {
    return new Date(s).toLocaleString("zh-CN");
  } catch {
    return s;
  }
}
