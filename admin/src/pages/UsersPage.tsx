import { useEffect, useState } from "react";
import Layout from "../components/Layout";
import { ErrorBox, Loading } from "../components/Ui";
import { RoleBadge } from "../components/Badges";
import { http } from "../services/http";
import { ROLE_DESC, ROLE_LABEL, currentRole } from "../services/auth";
import type { AdminUser } from "../types";

/** 用户与角色管理（仅管理员可见）。 */
export default function UsersPage() {
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");
  const [busyId, setBusyId] = useState("");
  const myRole = currentRole();

  async function reload() {
    setLoading(true);
    try {
      setUsers(await http.get<AdminUser[]>("/api/admin/users"));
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

  async function changeRole(u: AdminUser, role: string) {
    if (role === u.role) return;
    const ok = confirm(
      `确定把「${u.nickname || u.email}」的角色从「${ROLE_LABEL[u.role]}」` +
        `改为「${ROLE_LABEL[role]}」？\n\n${ROLE_DESC[role]}`
    );
    if (!ok) return;

    setBusyId(u.id);
    setErr("");
    setNotice("");
    try {
      await http.put(`/api/admin/users/${u.id}/role`, { role });
      setNotice(`已把 ${u.email} 改为 ${ROLE_LABEL[role]}`);
      await reload();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "修改失败");
    } finally {
      setBusyId("");
    }
  }

  if (myRole !== "ADMIN") {
    return (
      <Layout>
        <ErrorBox message="只有管理员可以访问用户管理" />
      </Layout>
    );
  }

  return (
    <Layout>
      <h1 className="text-2xl font-semibold text-gray-900">用户管理</h1>
      <p className="mt-1 text-sm text-gray-500">
        分配角色。新注册用户默认「后台用户」，需要提权才能审核或管理。
      </p>

      {err && <div className="mt-4"><ErrorBox message={err} /></div>}
      {notice && (
        <div className="mt-4 rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-700">
          {notice}
        </div>
      )}

      <div className="mt-5 grid gap-3 sm:grid-cols-3">
        {(["ADMIN", "OPERATOR", "EDITOR"] as const).map((r) => (
          <div key={r} className="rounded-lg border border-gray-200 bg-white p-4">
            <div className="flex items-center gap-2">
              <RoleBadge role={r} />
              <span className="text-sm text-gray-500">
                {users.filter((u) => u.role === r).length} 人
              </span>
            </div>
            <div className="mt-2 text-xs text-gray-500">{ROLE_DESC[r]}</div>
          </div>
        ))}
      </div>

      <div className="mt-6">
        {loading ? (
          <Loading />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>邮箱</th>
                  <th>昵称</th>
                  <th>角色</th>
                  <th>创建课程</th>
                  <th>注册时间</th>
                  <th className="w-40">调整角色</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="font-mono text-xs">{u.email}</td>
                    <td className="text-gray-600">{u.nickname || "—"}</td>
                    <td>
                      <RoleBadge role={u.role} />
                    </td>
                    <td className="text-gray-600">{u.course_count ?? 0}</td>
                    <td className="text-xs text-gray-500">
                      {u.created_at ? new Date(u.created_at).toLocaleDateString("zh-CN") : "—"}
                    </td>
                    <td>
                      <select
                        value={u.role}
                        disabled={busyId === u.id}
                        onChange={(e) => changeRole(u, e.target.value)}
                        className="rounded border border-gray-300 px-2 py-1 text-xs outline-none focus:border-blue-500 disabled:opacity-50"
                      >
                        <option value="ADMIN">管理员</option>
                        <option value="OPERATOR">运营</option>
                        <option value="EDITOR">后台用户</option>
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800">
        <div className="font-medium">规则说明</div>
        <ul className="mt-1 list-inside list-disc space-y-0.5">
          <li>不能修改自己的角色（防止误把自己降级后没人能改回来）</li>
          <li>系统至少保留一个管理员</li>
          <li>角色修改后对方**立即生效**（鉴权实时查库，不用重新登录）</li>
        </ul>
      </div>
    </Layout>
  );
}
