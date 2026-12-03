import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import Layout from "../components/Layout";
import { Empty, ErrorBox, ProgressBar, StatusBadge } from "../components/Ui";
import { SkeletonTable } from "../components/Skeleton";
import {
  BatchBar,
  HeaderCheckbox,
  Pagination,
  SortHeader,
  compareValues,
  useSortState,
} from "../components/Table";
import { useDialog } from "../components/Dialog";
import { useToast } from "../components/Toast";
import { IconBan, IconRefresh } from "../components/Icons";
import { courseApi, parseApi } from "../services/api";
import { can, currentRole } from "../services/auth";
import type { AdminCourse, JobStats, ParseJobDetail } from "../types";

const STATUS_TABS = [
  { key: "", label: "全部" },
  { key: "QUEUED", label: "排队中" },
  { key: "RUNNING", label: "运行中" },
  { key: "READY", label: "已完成" },
  { key: "FAILED", label: "失败" },
  { key: "CANCELLED", label: "已取消" },
];

/** 只有这两个状态可以取消（后端 DB 层也会拒绝其它状态） */
const CANCELLABLE = new Set(["QUEUED", "RUNNING"]);

type SortKey = "status" | "progress" | "nodeCount" | "createdAt" | "course";

export default function JobsPage() {
  const nav = useNavigate();
  const toast = useToast();
  const dialog = useDialog();
  const canCancel = can(currentRole(), "parse");

  const [jobs, setJobs] = useState<ParseJobDetail[]>([]);
  const [stats, setStats] = useState<JobStats | null>(null);
  const [courses, setCourses] = useState<AdminCourse[]>([]);
  const [status, setStatus] = useState("");
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [size, setSize] = useState(20);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [cancelling, setCancelling] = useState(false);
  const timer = useRef<number | null>(null);
  const { sort, toggle } = useSortState<SortKey>(null);

  const titleById = useMemo(() => {
    const m = new Map<string, string>();
    for (const c of courses) m.set(c.id, c.title);
    return m;
  }, [courses]);

  const reload = useCallback(async () => {
    try {
      const [r, s] = await Promise.all([
        parseApi.list(page - 1, size, status || undefined),
        parseApi.stats(),
      ]);
      setJobs(r.items);
      setTotal(r.total);
      setStats(s);
      setErr("");
    } catch (ex) {
      const message = ex instanceof Error ? ex.message : "加载失败";
      setErr(message);
      toast.error(message);
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, size, status]);

  useEffect(() => {
    void reload();
  }, [reload]);

  // 课程名映射（任务接口只回 courseId）
  useEffect(() => {
    courseApi
      .list()
      .then(setCourses)
      .catch(() => setCourses([]));
  }, []);

  // 切筛选/分页时清空选择
  useEffect(() => {
    setSelected(new Set());
  }, [status, page, size]);

  // 有活动任务时自动刷新
  useEffect(() => {
    const active = (stats?.queued ?? 0) + (stats?.running ?? 0) > 0;
    if (timer.current) {
      window.clearInterval(timer.current);
      timer.current = null;
    }
    if (!active) return;
    timer.current = window.setInterval(() => void reload(), 3000);
    return () => {
      if (timer.current) window.clearInterval(timer.current);
    };
  }, [stats?.queued, stats?.running, reload]);

  /** 表格内排序只作用于当前页数据（分页由后端负责） */
  const rows = useMemo(() => {
    const list = [...jobs];
    if (!sort) return list;
    const { key, dir } = sort;
    const pick = (j: ParseJobDetail): string | number | null => {
      switch (key) {
        case "status":
          return j.status;
        case "progress":
          return j.progress;
        case "nodeCount":
          return j.nodeCount;
        case "createdAt":
          return j.createdAt ? new Date(j.createdAt).getTime() : null;
        case "course":
          return titleById.get(j.courseId) ?? j.courseId;
        default:
          return null;
      }
    };
    list.sort((a, b) => {
      const r = compareValues(pick(a), pick(b));
      return dir === "asc" ? r : -r;
    });
    return list;
  }, [jobs, sort, titleById]);

  const selectedActive = rows.filter(
    (j) => selected.has(j.id) && CANCELLABLE.has(j.status)
  );
  const pageIds = rows.map((j) => j.id);
  const allPageSelected =
    pageIds.length > 0 && pageIds.every((id) => selected.has(id));
  const somePageSelected = pageIds.some((id) => selected.has(id));

  function toggleOne(id: string, checked: boolean) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (checked) next.add(id);
      else next.delete(id);
      return next;
    });
  }

  function togglePage(checked: boolean) {
    setSelected((prev) => {
      const next = new Set(prev);
      for (const id of pageIds) {
        if (checked) next.add(id);
        else next.delete(id);
      }
      return next;
    });
  }

  async function cancelOne(j: ParseJobDetail) {
    const ok = await dialog.confirm({
      title: "取消解析任务",
      message: (
        <>
          确定取消任务 <b className="font-mono">{j.id.slice(0, 8)}</b>？
          <br />
          取消后本次解析作废，已消耗的云端调用不会退回。
        </>
      ),
      confirmText: "取消任务",
      danger: true,
    });
    if (!ok) return;
    try {
      await parseApi.cancel(j.id);
      toast.success("任务已取消");
      await reload();
    } catch (ex) {
      toast.error(ex instanceof Error ? ex.message : "取消失败");
    }
  }

  async function cancelSelected() {
    const targets = selectedActive;
    if (targets.length === 0) return;

    const skipped = selected.size - targets.length;
    const ok = await dialog.confirm({
      title: "批量取消任务",
      message: (
        <>
          将取消 <b>{targets.length}</b> 个排队中/运行中的任务。
          {skipped > 0 && (
            <>
              <br />
              另外 {skipped} 个已结束的任务会被跳过（无法取消）。
            </>
          )}
          <br />
          已消耗的云端调用不会退回。
        </>
      ),
      confirmText: `取消 ${targets.length} 项`,
      danger: true,
    });
    if (!ok) return;

    setCancelling(true);
    let done = 0;
    const failures: string[] = [];
    for (const j of targets) {
      try {
        await parseApi.cancel(j.id);
        done += 1;
      } catch (ex) {
        failures.push(
          `${j.id.slice(0, 8)}：${ex instanceof Error ? ex.message : "取消失败"}`
        );
      }
    }
    setCancelling(false);
    setSelected(new Set());
    await reload();

    if (done > 0) toast.success(`已取消 ${done} 个任务`);
    if (failures.length > 0) {
      toast.error(`${failures.length} 个任务取消失败：${failures[0]}`);
    }
  }

  return (
    <Layout>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="page-title">解析任务</h1>
          <p className="page-desc">
            同一课程同时只允许一个任务运行；失败不会自动回退本地管线。
          </p>
        </div>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => void reload()}
        >
          <IconRefresh size={15} />
          刷新
        </button>
      </div>

      {err && (
        <div className="mt-4">
          <ErrorBox message={err} />
        </div>
      )}

      {stats && (
        <div className="card mt-4 flex flex-wrap gap-x-6 gap-y-2 px-5 py-3 text-sm">
          <span className="muted">
            排队 <b className="text-[var(--color-foreground)]">{stats.queued}</b>
          </span>
          <span className="muted">
            运行{" "}
            <b className="text-[var(--color-info-strong)]">{stats.running}</b>
          </span>
          <span className="muted">
            完成{" "}
            <b className="text-[var(--color-success-strong)]">{stats.ready}</b>
          </span>
          <span className="muted">
            失败{" "}
            <b className="text-[var(--color-destructive-strong)]">
              {stats.failed}
            </b>
          </span>
          <span className="muted">
            取消 <b className="text-[var(--color-foreground)]">{stats.cancelled}</b>
          </span>
        </div>
      )}

      {/* 状态页签 */}
      <div className="mt-4 flex flex-wrap items-center gap-2">
        {STATUS_TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => {
              setStatus(t.key);
              setPage(1);
            }}
            className={`btn btn-sm ${
              status === t.key ? "btn-primary" : "btn-secondary"
            }`}
            aria-pressed={status === t.key}
          >
            {t.label}
          </button>
        ))}
        <span className="ml-auto text-xs muted">共 {total} 条</span>
      </div>

      <div className="mt-3">
        <BatchBar
          count={selected.size}
          onClear={() => setSelected(new Set())}
        >
          {canCancel ? (
            <button
              type="button"
              className={`btn btn-sm ${
                selectedActive.length > 0 ? "btn-danger" : "btn-secondary"
              }`}
              onClick={cancelSelected}
              disabled={cancelling || selectedActive.length === 0}
              title={
                selectedActive.length === 0
                  ? "选中项中没有可取消的任务（仅排队中/运行中可取消）"
                  : undefined
              }
            >
              {cancelling ? (
                <>
                  <span className="spinner" aria-hidden="true" />
                  取消中…
                </>
              ) : (
                <>
                  <IconBan size={14} />
                  批量取消（{selectedActive.length}）
                </>
              )}
            </button>
          ) : (
            <span className="text-xs">当前角色无取消权限（需运营或管理员）</span>
          )}
        </BatchBar>
      </div>

      <div className="mt-3 space-y-3">
        {loading ? (
          <SkeletonTable rows={6} cols={8} />
        ) : rows.length === 0 ? (
          <Empty
            text={status ? "该状态下没有任务" : "还没有解析任务"}
            hint="在课程详情页点击「开始解析」会创建任务；课程需先审核通过并绑定视频"
            action={
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => nav("/courses")}
              >
                去课程列表
              </button>
            }
          />
        ) : (
          <>
            <div className="table-wrap">
              <table className="data-table">
                <caption className="sr-only">解析任务列表，可排序、可批量取消</caption>
                <thead>
                  <tr>
                    <th scope="col" className="w-12">
                      <HeaderCheckbox
                        checked={allPageSelected}
                        indeterminate={somePageSelected}
                        onChange={togglePage}
                        label="全选当前页任务"
                        disabled={pageIds.length === 0}
                      />
                    </th>
                    <th scope="col">任务 ID</th>
                    <SortHeader
                      label="课程"
                      field="course"
                      sort={sort}
                      onSort={toggle}
                    />
                    <SortHeader
                      label="状态"
                      field="status"
                      sort={sort}
                      onSort={toggle}
                    />
                    <SortHeader
                      label="进度"
                      field="progress"
                      sort={sort}
                      onSort={toggle}
                    />
                    <SortHeader
                      label="知识点"
                      field="nodeCount"
                      sort={sort}
                      onSort={toggle}
                    />
                    <SortHeader
                      label="发起时间"
                      field="createdAt"
                      sort={sort}
                      onSort={toggle}
                    />
                    <th scope="col" className="w-24">
                      操作
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((j) => {
                    const active = CANCELLABLE.has(j.status);
                    const checked = selected.has(j.id);
                    return (
                      <tr key={j.id} data-selected={checked || undefined}>
                        <td>
                          <input
                            type="checkbox"
                            className="checkbox"
                            checked={checked}
                            onChange={(e) => toggleOne(j.id, e.target.checked)}
                            aria-label={`选择任务 ${j.id.slice(0, 8)}`}
                          />
                        </td>
                        <td className="font-mono text-xs muted">
                          {j.id.slice(0, 8)}
                        </td>
                        <td>
                          <button
                            type="button"
                            className="text-link max-w-[220px] truncate text-left"
                            onClick={() => nav(`/courses/${j.courseId}`)}
                            title={titleById.get(j.courseId) ?? j.courseId}
                          >
                            {titleById.get(j.courseId) ??
                              `课程 ${j.courseId.slice(0, 8)}`}
                          </button>
                        </td>
                        <td>
                          <StatusBadge status={j.status} />
                        </td>
                        <td>
                          {active ? (
                            <ProgressBar value={j.progress} />
                          ) : (
                            <span className="text-xs muted">
                              {Math.round(j.progress * 100)}%
                            </span>
                          )}
                        </td>
                        <td className="tabular-nums">{j.nodeCount}</td>
                        <td className="text-xs muted">{fmtTime(j.createdAt)}</td>
                        <td>
                          {active && canCancel && (
                            <button
                              type="button"
                              onClick={() => cancelOne(j)}
                              className="text-sm text-[var(--color-destructive)] hover:underline"
                            >
                              取消
                            </button>
                          )}
                          {j.status === "FAILED" && j.error && (
                            <span
                              title={j.error}
                              className="cursor-help text-xs muted"
                            >
                              查看错误
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <Pagination
              page={page}
              size={size}
              total={total}
              onPage={setPage}
              onSize={(s) => {
                setSize(s);
                setPage(1);
              }}
              sizeOptions={[10, 20, 50, 100]}
            />
          </>
        )}
      </div>
    </Layout>
  );
}

function fmtTime(s: string | null | undefined): string {
  if (!s) return "—";
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s;
  return d.toLocaleString("zh-CN");
}
