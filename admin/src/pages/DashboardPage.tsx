import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Layout from "../components/Layout";
import { ErrorBox, Loading, StatusBadge } from "../components/Ui";
import { courseApi, groupApi, parseApi } from "../services/api";
import type { AdminCourse, CourseGroup, JobStats } from "../types";

export default function DashboardPage() {
  const [groups, setGroups] = useState<CourseGroup[]>([]);
  const [courses, setCourses] = useState<AdminCourse[]>([]);
  const [stats, setStats] = useState<JobStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  useEffect(() => {
    (async () => {
      try {
        const [g, c, s] = await Promise.all([
          groupApi.list(),
          courseApi.list(),
          parseApi.stats(),
        ]);
        setGroups(g);
        setCourses(c);
        setStats(s);
      } catch (ex) {
        setErr(ex instanceof Error ? ex.message : "加载失败");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) return <Layout><Loading /></Layout>;
  if (err) return <Layout><ErrorBox message={err} /></Layout>;

  const ready = courses.filter((c) => c.last_parse?.status === "READY");
  const notParsed = courses.filter((c) => !c.last_parse);
  const totalNodes = ready.reduce((s, c) => s + (c.last_parse?.node_count ?? 0), 0);

  return (
    <Layout>
      <h1 className="text-2xl font-semibold text-gray-900">概览</h1>
      <p className="mt-1 text-sm text-gray-500">
        课程结构与解析任务的整体情况
      </p>

      {/* 指标卡 */}
      <div className="mt-6 grid grid-cols-2 gap-4 md:grid-cols-4">
        <Card label="大课程" value={groups.length} />
        <Card label="课程" value={courses.length} />
        <Card label="已解析" value={ready.length} hint={`共 ${totalNodes} 个知识点`} />
        <Card
          label="待解析"
          value={notParsed.length}
          hint={notParsed.length ? "需要上传视频" : "全部完成"}
          warn={notParsed.length > 0}
        />
      </div>

      {/* 任务状态 */}
      {stats && (
        <div className="mt-6 rounded-lg border border-gray-200 bg-white p-5">
          <div className="text-sm font-medium text-gray-700">解析任务</div>
          <div className="mt-3 flex flex-wrap gap-6 text-sm">
            <StatItem label="排队" value={stats.queued} />
            <StatItem label="运行中" value={stats.running} />
            <StatItem label="已完成" value={stats.ready} />
            <StatItem label="失败" value={stats.failed} danger={stats.failed > 0} />
            <StatItem label="已取消" value={stats.cancelled} />
          </div>
        </div>
      )}

      {/* 最近课程 */}
      <div className="mt-6">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-base font-medium text-gray-800">最近课程</h2>
          <Link to="/courses" className="text-sm text-blue-600 hover:underline">
            查看全部 →
          </Link>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>标题</th>
                <th>大课程</th>
                <th>解析状态</th>
                <th>知识点</th>
              </tr>
            </thead>
            <tbody>
              {courses.slice(0, 8).map((c) => (
                <tr key={c.id}>
                  <td>
                    <Link
                      to={`/courses/${c.id}`}
                      className="text-blue-600 hover:underline"
                    >
                      {c.title}
                    </Link>
                  </td>
                  <td className="text-gray-600">{c.group_title ?? "未分类"}</td>
                  <td>
                    <StatusBadge status={c.last_parse?.status} />
                  </td>
                  <td className="text-gray-600">
                    {c.last_parse?.node_count ?? 0}
                  </td>
                </tr>
              ))}
              {courses.length === 0 && (
                <tr>
                  <td colSpan={4} className="text-center text-gray-400 py-8">
                    还没有课程，去「课程」页新建
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </Layout>
  );
}

function Card({
  label,
  value,
  hint,
  warn,
}: {
  label: string;
  value: number;
  hint?: string;
  warn?: boolean;
}) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white p-4">
      <div className="text-xs text-gray-500">{label}</div>
      <div
        className={`mt-1 text-2xl font-semibold ${
          warn ? "text-amber-600" : "text-gray-900"
        }`}
      >
        {value}
      </div>
      {hint && <div className="mt-0.5 text-xs text-gray-400">{hint}</div>}
    </div>
  );
}

function StatItem({
  label,
  value,
  danger,
}: {
  label: string;
  value: number;
  danger?: boolean;
}) {
  return (
    <div>
      <span className="text-gray-500">{label}：</span>
      <span className={danger ? "font-medium text-red-600" : "font-medium"}>
        {value}
      </span>
    </div>
  );
}
