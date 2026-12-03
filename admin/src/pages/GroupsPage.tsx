import { useEffect, useState } from "react";
import Layout from "../components/Layout";
import { Empty, ErrorBox, Loading } from "../components/Ui";
import { groupApi } from "../services/api";
import type { CourseGroup } from "../types";

export default function GroupsPage() {
  const [groups, setGroups] = useState<CourseGroup[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [editing, setEditing] = useState<CourseGroup | null>(null);
  const [title, setTitle] = useState("");
  const [desc, setDesc] = useState("");
  const [busy, setBusy] = useState(false);

  async function reload() {
    setLoading(true);
    try {
      setGroups(await groupApi.list());
      setErr("");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void reload();
  }, []);

  function startCreate() {
    setEditing(null);
    setTitle("");
    setDesc("");
  }

  function startEdit(g: CourseGroup) {
    setEditing(g);
    setTitle(g.title);
    setDesc(g.description ?? "");
  }

  async function save() {
    if (!title.trim()) {
      setErr("标题不能为空");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      if (editing) {
        await groupApi.update(editing.id, { title: title.trim(), description: desc });
      } else {
        await groupApi.create({ title: title.trim(), description: desc });
      }
      startCreate();
      await reload();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "保存失败");
    } finally {
      setBusy(false);
    }
  }

  async function remove(g: CourseGroup) {
    if (!confirm(`确定删除大课程「${g.title}」？下面还有课程时会拒绝删除。`)) return;
    try {
      await groupApi.remove(g.id);
      await reload();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "删除失败");
    }
  }

  return (
    <Layout>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-gray-900">大课程</h1>
          <p className="mt-1 text-sm text-gray-500">
            只做分类，不承载业务语义。课程归属到这里便于分组浏览。
          </p>
        </div>
        <button
          onClick={startCreate}
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          新建大课程
        </button>
      </div>

      {err && <div className="mt-4"><ErrorBox message={err} /></div>}

      {/* 编辑表单 */}
      <div className="mt-6 rounded-lg border border-gray-200 bg-white p-5">
        <div className="text-sm font-medium text-gray-700">
          {editing ? `编辑：${editing.title}` : "新建大课程"}
        </div>
        <div className="mt-3 flex flex-wrap items-end gap-3">
          <div className="min-w-[200px] flex-1">
            <label className="block text-xs text-gray-500 mb-1">标题</label>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="如：操作系统"
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
            />
          </div>
          <div className="min-w-[240px] flex-[2]">
            <label className="block text-xs text-gray-500 mb-1">描述（可选）</label>
            <input
              value={desc}
              onChange={(e) => setDesc(e.target.value)}
              placeholder="一句话说明"
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
            />
          </div>
          <button
            onClick={save}
            disabled={busy}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-60"
          >
            {busy ? "保存中…" : "保存"}
          </button>
          {editing && (
            <button
              onClick={startCreate}
              className="rounded-lg border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
            >
              取消
            </button>
          )}
        </div>
      </div>

      {/* 列表 */}
      <div className="mt-6">
        {loading ? (
          <Loading />
        ) : groups.length === 0 ? (
          <Empty text="还没有大课程" />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>标题</th>
                  <th>描述</th>
                  <th>课程数</th>
                  <th>排序</th>
                  <th className="w-32">操作</th>
                </tr>
              </thead>
              <tbody>
                {groups.map((g) => (
                  <tr key={g.id}>
                    <td className="font-medium">{g.title}</td>
                    <td className="text-gray-600">{g.description || "—"}</td>
                    <td className="text-gray-600">{g.course_count ?? 0}</td>
                    <td className="text-gray-500">{g.sort_order}</td>
                    <td>
                      <button
                        onClick={() => startEdit(g)}
                        className="text-sm text-blue-600 hover:underline"
                      >
                        编辑
                      </button>
                      <button
                        onClick={() => remove(g)}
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
