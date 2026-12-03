import { useCallback, useEffect, useRef, useState } from "react";
import Layout from "../components/Layout";
import { Empty, ErrorBox, Loading, ProgressBar, StatusBadge } from "../components/Ui";
import { parseApi } from "../services/api";
import type { JobStats, ParseJobDetail } from "../types";

const STATUS_TABS = [
  { key: "", label: "全部" },
  { key: "QUEUED", label: "排队中" },
  { key: "RUNNING", label: "运行中" },
  { key: "READY", label: "已完成" },
  { key: "FAILED", label: "失败" },
  { key: "CANCELLED", label: "已取消" },
];

export default function JobsPage() {
  const [jobs, setJobs] = useState<ParseJobDetail[]>([]);
  const [stats, setStats] = useState<JobStats | null>(null);
  const [status, setStatus] = useState("");
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const timer = useRef<number | null>(null);

  const reload = useCallback(async () => {
    try {
      const [r, s] = await Promise.all([
        parseApi.list(0, 50, status || undefined),
        parseApi.stats(),
      ]);
      setJobs(r.items);
      setTotal(r.total);
      setStats(s);
      setErr("");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }, [status]);

  useEffect(() => {
    void reload();
  }, [reload]);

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

  async function cancel(job: ParseJobDetail) {
    try {
      await parseApi.cancel(job.id);
      await reload();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "取消失败");
    }
  }

  return (
    <Layout>
      <h1 className="text-2xl font-semibold text-gray-900">解析任务</h1>
      <p className="mt-1 text-sm text-gray-500">
        同一课程同时只允许一个任务运行；失败不会自动回退本地管线。
      </p>

      {err && <div className="mt-4"><ErrorBox message={err} /></div>}

      {stats && (
        <div className="mt-5 flex flex-wrap gap-5 rounded-lg border border-gray-200 bg-white px-5 py-3 text-sm">
          <span className="text-gray-500">
            排队 <b className="text-gray-900">{stats.queued}</b>
          </span>
          <span className="text-gray-500">
            运行 <b className="text-blue-600">{stats.running}</b>
          </span>
          <span className="text-gray-500">
            完成 <b className="text-green-600">{stats.ready}</b>
          </span>
          <span className="text-gray-500">
            失败 <b className="text-red-600">{stats.failed}</b>
          </span>
          <span className="text-gray-500">
            取消 <b className="text-gray-900">{stats.cancelled}</b>
          </span>
        </div>
      )}

      {/* 状态页签 */}
      <div className="mt-5 flex flex-wrap gap-2">
        {STATUS_TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => setStatus(t.key)}
            className={`rounded-lg px-3 py-1.5 text-sm ${
              status === t.key
                ? "bg-blue-600 text-white"
                : "border border-gray-300 text-gray-700 hover:bg-gray-50"
            }`}
          >
            {t.label}
          </button>
        ))}
        <span className="ml-auto self-center text-xs text-gray-400">
          共 {total} 条
        </span>
      </div>

      <div className="mt-3">
        {loading ? (
          <Loading />
        ) : jobs.length === 0 ? (
          <Empty text="没有任务" />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>任务 ID</th>
                  <th>课程</th>
                  <th>状态</th>
                  <th>进度</th>
                  <th>知识点</th>
                  <th>创建时间</th>
                  <th className="w-24">操作</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((j) => {
                  const active = j.status === "QUEUED" || j.status === "RUNNING";
                  return (
                    <tr key={j.id}>
                      <td className="font-mono text-xs text-gray-500">
                        {j.id.slice(0, 8)}
                      </td>
                      <td className="font-mono text-xs text-gray-600">
                        {j.courseId.slice(0, 8)}
                      </td>
                      <td>
                        <StatusBadge status={j.status} />
                      </td>
                      <td>
                        {active ? (
                          <ProgressBar value={j.progress} />
                        ) : (
                          <span className="text-xs text-gray-400">
                            {Math.round(j.progress * 100)}%
                          </span>
                        )}
                      </td>
                      <td className="text-gray-600">{j.nodeCount}</td>
                      <td className="text-xs text-gray-500">
                        {fmtTime(j.createdAt)}
                      </td>
                      <td>
                        {active && (
                          <button
                            onClick={() => cancel(j)}
                            className="text-sm text-red-600 hover:underline"
                          >
                            取消
                          </button>
                        )}
                        {j.status === "FAILED" && j.error && (
                          <span
                            title={j.error}
                            className="cursor-help text-sm text-gray-400"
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
        )}
      </div>
    </Layout>
  );
}

function fmtTime(s: string | null | undefined): string {
  if (!s) return "—";
  try {
    return new Date(s).toLocaleString("zh-CN");
  } catch {
    return s;
  }
}
