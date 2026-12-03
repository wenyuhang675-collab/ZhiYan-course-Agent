import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Layout from "../components/Layout";
import { Empty, ErrorBox, Loading, StatusBadge } from "../components/Ui";
import { courseApi, groupApi } from "../services/api";
import type { AdminCourse, CourseGroup } from "../types";

export default function CoursesPage() {
  const [groups, setGroups] = useState<CourseGroup[]>([]);
  const [courses, setCourses] = useState<AdminCourse[]>([]);
  const [groupId, setGroupId] = useState("");
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [title, setTitle] = useState("");
  const [newGroup, setNewGroup] = useState("");
  const [busy, setBusy] = useState(false);

  async function reload() {
    setLoading(true);
    try {
      const [g, c] = await Promise.all([
        groupApi.list(),
        courseApi.list(groupId || undefined),
      ]);
      setGroups(g);
      setCourses(c);
      setErr("");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [groupId]);

  async function create() {
    if (!title.trim()) {
      setErr("课程标题不能为空");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      await courseApi.create({
        title: title.trim(),
        group_id: newGroup || undefined,
      });
      setTitle("");
      await reload();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "创建失败");
    } finally {
      setBusy(false);
    }
  }

  async function remove(c: AdminCourse) {
    if (!confirm(`确定删除课程「${c.title}」？已有知识点不会被自动清理。`)) return;
    try {
      await courseApi.remove(c.id);
      await reload();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "删除失败");
    }
  }

  return (
    <Layout>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-gray-900">课程</h1>
          <p className="mt-1 text-sm text-gray-500">
            课程与视频 1:1 绑定。一个视频只能挂在一门课上，避免重复解析覆盖。
          </p>
        </div>
        <Link
          to="/courses/new"
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          + 新建课程
        </Link>
      </div>

      {err && <div className="mt-4"><ErrorBox message={err} /></div>}

      {/* 新建 */}
      <div className="mt-6 rounded-lg border border-gray-200 bg-white p-5">
        <div className="text-sm font-medium text-gray-700">新建课程</div>
        <div className="mt-3 flex flex-wrap items-end gap-3">
          <div className="min-w-[220px] flex-1">
            <label className="block text-xs text-gray-500 mb-1">课程标题</label>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="如：2.1.1 进程的概念、组成、特征"
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
            />
          </div>
          <div className="min-w-[180px]">
            <label className="block text-xs text-gray-500 mb-1">大课程</label>
            <select
              value={newGroup}
              onChange={(e) => setNewGroup(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
            >
              <option value="">未分类</option>
              {groups.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.title}
                </option>
              ))}
            </select>
          </div>
          <button
            onClick={create}
            disabled={busy}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-60"
          >
            {busy ? "创建中…" : "创建"}
          </button>
        </div>
      </div>

      {/* 筛选 */}
      <div className="mt-6 flex items-center gap-3">
        <label className="text-sm text-gray-600">按大课程筛选：</label>
        <select
          value={groupId}
          onChange={(e) => setGroupId(e.target.value)}
          className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm outline-none focus:border-blue-500"
        >
          <option value="">全部</option>
          {groups.map((g) => (
            <option key={g.id} value={g.id}>
              {g.title}
            </option>
          ))}
        </select>
        <span className="text-xs text-gray-400">共 {courses.length} 门</span>
      </div>

      {/* 列表 */}
      <div className="mt-3">
        {loading ? (
          <Loading />
        ) : courses.length === 0 ? (
          <Empty text="还没有课程" />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>标题</th>
                  <th>code</th>
                  <th>大课程</th>
                  <th>解析状态</th>
                  <th>知识点</th>
                  <th className="w-40">操作</th>
                </tr>
              </thead>
              <tbody>
                {courses.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <Link
                        to={`/courses/${c.id}`}
                        className="font-medium text-blue-600 hover:underline"
                      >
                        {c.title}
                      </Link>
                    </td>
                    <td className="font-mono text-xs text-gray-500">{c.code}</td>
                    <td className="text-gray-600">{c.group_title ?? "未分类"}</td>
                    <td>
                      <StatusBadge status={c.last_parse?.status} />
                    </td>
                    <td className="text-gray-600">
                      {c.last_parse?.node_count ?? 0}
                    </td>
                    <td>
                      <Link
                        to={`/courses/${c.id}`}
                        className="text-sm text-blue-600 hover:underline"
                      >
                        详情
                      </Link>
                      <button
                        onClick={() => remove(c)}
                        className="ml-3 text-sm text-red-600 hover:underline"
                      >
                        删除
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </Layout>
  );
}
