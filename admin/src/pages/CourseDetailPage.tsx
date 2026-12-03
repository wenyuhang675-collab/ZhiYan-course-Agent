import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import Layout from "../components/Layout";
import Breadcrumb from "../components/Breadcrumb";
import {
  ErrorBox,
  FieldError,
  NoticeBox,
  ProgressBar,
  StatusBadge,
} from "../components/Ui";
import { ReviewBadge } from "../components/Badges";
import { SkeletonBlock } from "../components/Skeleton";
import { useDialog } from "../components/Dialog";
import { useToast } from "../components/Toast";
import { IconSpark } from "../components/Icons";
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
  const nav = useNavigate();
  const toast = useToast();
  const dialog = useDialog();

  const [course, setCourse] = useState<AdminCourse | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [force, setForce] = useState(false);
  const [nodes, setNodes] = useState<NodeItem[]>([]);

  // 知识点校对状态（2026-12-03）
  const [editing, setEditing] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editSummary, setEditSummary] = useState("");
  const [editVr, setEditVr] = useState("");
  const [editErr, setEditErr] = useState("");
  const [saving, setSaving] = useState(false);

  /** 运营/管理员才能改知识点（后端也会拦，这只是按钮显隐） */
  const canEditNode = can(currentRole(), "review");
  const timer = useRef<number | null>(null);

  const reload = useCallback(async () => {
    try {
      const c = await courseApi.get(id);
      setCourse(c);
      setErr("");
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
      const message = ex instanceof Error ? ex.message : "加载失败";
      setErr(message);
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
    if (willOverwrite && force) {
      const ok = await dialog.confirm({
        title: "重新解析课程",
        message: (
          <>
            确定重新解析「<b>{course.title}</b>」？
            <br />
            当前已有 <b>{lp?.node_count ?? 0}</b> 个知识点，重新解析会先清空再写入。
            <br />
            本次调用约消耗 ¥0.25。
          </>
        ),
        confirmText: "重新解析",
        danger: true,
      });
      if (!ok) return;
    }

    setBusy(true);
    setErr("");
    try {
      const r = await parseApi.start(course.id, {
        force,
        expectedVersion: lp?.version,
      });
      toast.success(r.message);
      await reload();
    } catch (ex) {
      const message =
        ex instanceof ConflictError
          ? ex.message
          : ex instanceof Error
            ? ex.message
            : "触发失败";
      setErr(message);
      toast.error(message);
    } finally {
      setBusy(false);
    }
  }

  async function cancelJob() {
    const lp = course?.last_parse;
    if (!lp) return;
    const ok = await dialog.confirm({
      title: "取消解析任务",
      message: "取消后本次解析作废，已消耗的云端调用不会退回。",
      confirmText: "取消任务",
      danger: true,
    });
    if (!ok) return;
    try {
      await parseApi.cancel(lp.job_id);
      toast.success("任务已取消");
      await reload();
    } catch (ex) {
      const message = ex instanceof Error ? ex.message : "取消失败";
      setErr(message);
      toast.error(message);
    }
  }

  function startEdit(n: NodeItem) {
    setEditing(n.index);
    setEditTitle(n.title);
    setEditSummary("");
    setEditVr(n.visual_relations);
    setEditErr("");
  }

  /**
   * 保存校对。只提交真正改过的字段 —— 没改的不传，避免无谓的索引重建。
   */
  async function saveEdit(index: number) {
    const cur = nodes.find((x) => x.index === index);
    if (!cur) return;

    if (!editTitle.trim()) {
      setEditErr("标题不能为空");
      return;
    }
    setEditErr("");

    const patch: {
      title?: string;
      summary?: string;
      visual_relations?: string;
    } = {};
    if (editTitle.trim() !== cur.title) patch.title = editTitle.trim();
    if (editVr.trim() !== cur.visual_relations) {
      patch.visual_relations = editVr.trim();
    }
    if (editSummary.trim()) patch.summary = editSummary.trim();

    if (Object.keys(patch).length === 0) {
      setEditing(null);
      toast.info("没有改动");
      return;
    }

    setSaving(true);
    try {
      await nodeApi.patch(id, index, patch);
      setEditing(null);
      toast.success(`已保存知识点 #${index} 的修改`);
      await reload();
    } catch (ex) {
      const message = ex instanceof Error ? ex.message : "保存失败";
      setEditErr(message);
      toast.error(message);
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <Layout>
        <div className="space-y-4">
          <SkeletonBlock width={220} height={14} />
          <SkeletonBlock width={360} height={26} />
          <div className="card card-pad space-y-3">
            <SkeletonBlock width={90} height={14} />
            <SkeletonBlock width="60%" height={14} />
            <SkeletonBlock width={110} height={32} />
          </div>
          <div className="card card-pad space-y-3">
            {Array.from({ length: 4 }).map((_, i) => (
              <SkeletonBlock key={i} width="80%" height={14} />
            ))}
          </div>
        </div>
      </Layout>
    );
  }

  if (!course) {
    return (
      <Layout>
        <h1 className="page-title">课程详情</h1>
        <div className="mt-4">
          <ErrorBox message={err || "课程不存在"} />
        </div>
        <button
          type="button"
          className="btn btn-secondary mt-4"
          onClick={() => nav("/courses")}
        >
          返回课程列表
        </button>
      </Layout>
    );
  }

  const lp: ParseInfo | null | undefined = course.last_parse;
  const running = lp?.status === "QUEUED" || lp?.status === "RUNNING";
  const hasVideo = (course.sections ?? []).some((s) => s.video_url);
  const reviewStatus = course.review_status;

  return (
    <Layout>
      <Breadcrumb
        items={[
          { label: "首页", to: "/" },
          { label: "课程", to: "/courses" },
          { label: course.title },
        ]}
      />

      <div className="mt-2 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="page-title break-words">{course.title}</h1>
          <div className="mt-1 flex flex-wrap items-center gap-2 text-sm">
            <span className="font-mono text-xs muted">{course.code}</span>
            <span className="muted" aria-hidden="true">
              ·
            </span>
            <span className="muted">{course.group_title ?? "未分类"}</span>
            <ReviewBadge status={reviewStatus} />
          </div>
        </div>
        <StatusBadge status={lp?.status} />
      </div>

      {err && (
        <div className="mt-4">
          <ErrorBox message={err} />
        </div>
      )}

      {reviewStatus && reviewStatus !== "APPROVED" && (
        <div className="mt-4">
          <NoticeBox tone="warning">
            {reviewStatus === "PENDING"
              ? "该课程尚未审核通过，触发解析会被后端拒绝（审核是成本闸门，每次解析约 ¥0.25）。"
              : reviewStatus === "REJECTED"
                ? `该课程已被驳回${course.review_note ? `：${course.review_note}` : ""}。修改后需重新提交审核。`
                : "该课程已下架，前台不可见。重新上架后才能触发解析。"}
          </NoticeBox>
        </div>
      )}

      {/* 解析控制 */}
      <section className="card card-pad mt-5" aria-label="解析控制">
        <div className="card-head">
          <h2 className="section-title">解析</h2>
          <span className="text-xs muted">
            预估约 47 秒 / 约 ¥0.25（云端多模态，失败不回退本地）
          </span>
        </div>

        {running && lp && (
          <div className="mt-3">
            <div className="flex flex-wrap items-center gap-3 text-sm">
              <ProgressBar value={lp.progress} />
              <span className="muted">{lp.stage || "处理中"}</span>
            </div>
            <button
              type="button"
              onClick={cancelJob}
              className="btn btn-secondary mt-3"
            >
              取消任务
            </button>
          </div>
        )}

        {!running && (
          <div className="mt-3 space-y-3">
            {!hasVideo && (
              <NoticeBox tone="warning">
                该课程还没有绑定视频。请先在小节里上传视频，再触发解析。
              </NoticeBox>
            )}
            {lp?.status === "READY" && (
              <div className="text-sm">
                已于 {fmtTime(lp.finished_at)} 解析完成，产出{" "}
                <span className="font-semibold">{lp.node_count}</span> 个知识点。
              </div>
            )}
            {lp?.status === "FAILED" && (
              <ErrorBox message={`上次解析失败：${lp.error || "未知原因"}`} />
            )}

            <label className="flex cursor-pointer items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={force}
                onChange={(e) => setForce(e.target.checked)}
                className="checkbox"
              />
              强制重新解析（会覆盖已有知识点）
            </label>

            <button
              type="button"
              onClick={startParse}
              disabled={busy || !hasVideo || (reviewStatus !== "APPROVED" && !!reviewStatus)}
              className="btn btn-primary min-w-[100px]"
              title={
                reviewStatus && reviewStatus !== "APPROVED"
                  ? "课程需审核通过后才能解析"
                  : undefined
              }
            >
              {busy ? (
                <>
                  <span className="spinner" aria-hidden="true" />
                  提交中…
                </>
              ) : (
                "开始解析"
              )}
            </button>
          </div>
        )}
      </section>

      {/* 小节 */}
      <section className="mt-6">
        <h2 className="section-title mb-3">小节与视频</h2>
        <div className="table-wrap">
          <table className="data-table">
            <caption className="sr-only">课程小节与视频绑定情况</caption>
            <thead>
              <tr>
                <th scope="col" className="w-16">
                  序号
                </th>
                <th scope="col">标题</th>
                <th scope="col">视频</th>
                <th scope="col" className="w-24">
                  时长
                </th>
              </tr>
            </thead>
            <tbody>
              {(course.sections ?? []).map((s) => (
                <tr key={s.id}>
                  <td className="muted">{s.order_index}</td>
                  <td>{s.title}</td>
                  <td className="font-mono text-xs muted">
                    {s.video_url ? (
                      s.video_url
                    ) : (
                      <span className="badge badge-warning">未绑定</span>
                    )}
                  </td>
                  <td className="tabular-nums">
                    {s.duration ? `${Math.round(s.duration)}s` : "—"}
                  </td>
                </tr>
              ))}
              {(course.sections ?? []).length === 0 && (
                <tr>
                  <td colSpan={4} className="py-8 text-center muted">
                    没有小节
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* 知识点 */}
      {nodes.length > 0 && (
        <section className="mt-6">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="section-title">
              知识点（{nodes.length}）
            </h2>
            <span className="text-xs muted">
              图示关系 {nodes.filter((n) => n.visual_relations).length}/
              {nodes.length}　·　本地 OCR 无法产出图示关系
            </span>
          </div>
          <div className="space-y-2">
            {nodes.map((n) => (
              <article key={n.index} className="card px-4 py-3">
                {editing === n.index ? (
                  /* ---------- 编辑态 ---------- */
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs muted">#{n.index}</span>
                      <span className="text-xs muted">
                        {fmtSec(n.start)} – {fmtSec(n.end)}
                        <span className="ml-1">（时间轴不可改）</span>
                      </span>
                    </div>
                    <div className="field">
                      <label
                        className="field-label"
                        htmlFor={`node-title-${n.index}`}
                      >
                        标题 <span className="field-required">*</span>
                      </label>
                      <input
                        id={`node-title-${n.index}`}
                        value={editTitle}
                        onChange={(e) => {
                          setEditTitle(e.target.value);
                          if (editErr) setEditErr("");
                        }}
                        placeholder="标题"
                        className="input"
                        aria-invalid={editErr ? "true" : undefined}
                      />
                      {editErr && <FieldError>{editErr}</FieldError>}
                    </div>
                    <div className="field">
                      <label
                        className="field-label"
                        htmlFor={`node-vr-${n.index}`}
                      >
                        图示关系
                      </label>
                      <input
                        id={`node-vr-${n.index}`}
                        value={editVr}
                        onChange={(e) => setEditVr(e.target.value)}
                        placeholder="图示关系"
                        className="input"
                      />
                    </div>
                    <div className="field">
                      <label
                        className="field-label"
                        htmlFor={`node-summary-${n.index}`}
                      >
                        总结
                      </label>
                      <textarea
                        id={`node-summary-${n.index}`}
                        value={editSummary}
                        onChange={(e) => setEditSummary(e.target.value)}
                        placeholder="留空则不修改"
                        rows={2}
                        className="textarea"
                      />
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => saveEdit(n.index)}
                        disabled={saving}
                        className="btn btn-sm btn-primary min-w-[64px]"
                      >
                        {saving ? (
                          <span className="spinner" aria-hidden="true" />
                        ) : (
                          "保存"
                        )}
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditing(null)}
                        className="btn btn-sm btn-secondary"
                      >
                        取消
                      </button>
                    </div>
                  </div>
                ) : (
                  /* ---------- 展示态 ---------- */
                  <>
                    <div className="flex flex-wrap items-baseline gap-3">
                      <span className="font-mono text-xs muted">#{n.index}</span>
                      <span className="font-medium">{n.title}</span>
                      <span className="ml-auto font-mono text-xs muted">
                        {fmtSec(n.start)} – {fmtSec(n.end)}
                      </span>
                      {canEditNode && (
                        <button
                          type="button"
                          onClick={() => startEdit(n)}
                          className="text-link text-xs"
                        >
                          校对
                        </button>
                      )}
                    </div>
                    {n.visual_relations ? (
                      <div className="mt-1.5 text-xs">
                        <span className="badge badge-info mr-1">图示</span>
                        {n.visual_relations}
                      </div>
                    ) : (
                      <div className="mt-1.5 text-xs muted">
                        <span className="badge badge-muted mr-1">图示</span>
                        无（该页无可识别的图示关系）
                      </div>
                    )}
                  </>
                )}
              </article>
            ))}
          </div>
        </section>
      )}

      {lp?.status === "READY" && nodes.length === 0 && (
        <div className="mt-6">
          <NoticeBox>
            <span className="inline-flex items-center gap-1.5">
              <IconSpark size={14} />
              解析已完成但暂时读不到知识点，稍后刷新重试。
            </span>
          </NoticeBox>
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
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s;
  return d.toLocaleString("zh-CN");
}
