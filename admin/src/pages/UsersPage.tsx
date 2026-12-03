import { useCallback, useEffect, useMemo, useState } from "react";
import Layout from "../components/Layout";
import Breadcrumb from "../components/Breadcrumb";
import { Empty, ErrorBox } from "../components/Ui";
import { RoleBadge } from "../components/Badges";
import { SkeletonTable } from "../components/Skeleton";
import {
  Pagination,
  SortHeader,
  compareValues,
  useSortState,
} from "../components/Table";
import { useDialog } from "../components/Dialog";
import { useToast } from "../components/Toast";
import { IconUsers } from "../components/Icons";
import { http } from "../services/http";
import { ROLE_DESC, ROLE_LABEL, currentRole } from "../services/auth";
import type { AdminUser } from "../types";

type SortKey = "email" | "nickname" | "role" | "course_count" | "created_at";

const PAGE_SIZE = 10;

/** 用户与角色管理（仅管理员可见）。 */
export default function UsersPage() {
  const toast = useToast();
  const dialog = useDialog();
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [busyId, setBusyId] = useState("");
  const [page, setPage] = useState(1);
  const [size, setSize] = useState(PAGE_SIZE);
  const { sort, toggle } = useSortState<SortKey>(null);
  const myRole = currentRole();

  const reload = useCallback(async () => {
    setLoading(true);
    try {
      setUsers(await http.get<AdminUser[]>("/api/admin/users"));
      setErr("");
    } catch (ex) {
      const message = ex instanceof Error ? ex.message : "加载失败";
      setErr(message);
      toast.error(message);
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const sorted = useMemo(() => {
    const list = [...users];
    if (!sort) return list;
    const { key, dir } = sort;
    const pick = (u: AdminUser): string | number | null => {
      switch (key) {
        case "email":
          return u.email;
        case "nickname":
          return u.nickname ?? "";
        case "role":
          return u.role;
        case "course_count":
          return u.course_count ?? 0;
        case "created_at":
          return u.created_at ? new Date(u.created_at).getTime() : null;
        default:
          return null;
      }
    };
    list.sort((a, b) => {
      const r = compareValues(pick(a), pick(b));
      return dir === "asc" ? r : -r;
    });
    return list;
  }, [users, sort]);

  const totalPages = Math.max(1, Math.ceil(sorted.length / size));
  const currentPage = Math.min(page, totalPages);
  const rows = useMemo(
    () => sorted.slice((currentPage - 1) * size, currentPage * size),
    [sorted, currentPage, size]
  );

  async function changeRole(u: AdminUser, role: string) {
    if (role === u.role) return;
    const ok = await dialog.confirm({
      title: "修改角色",
      message: (
        <>
          确定把「<b>{u.nickname || u.email}</b>」的角色从「
          {ROLE_LABEL[u.role]}」改为「{ROLE_LABEL[role]}」？
          <br />
          {ROLE_DESC[role]}
        </>
      ),
      confirmText: "修改",
      danger: role === "EDITOR",
    });
    if (!ok) {
      // 用户取消时把 select 的值重置回去：受控组件由 users state 驱动，
      // 失败路径不需要做任何事（state 里仍是旧角色）。
      return;
    }

    setBusyId(u.id);
    setErr("");
    try {
      await http.put(`/api/admin/users/${u.id}/role`, { role });
      toast.success(`已把 ${u.email} 改为 ${ROLE_LABEL[role]}`);
      await reload();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "修改失败");
      toast.error(ex instanceof Error ? ex.message : "修改失败");
    } finally {
      setBusyId("");
    }
  }

  if (myRole !== "ADMIN") {
    return (
      <Layout>
        <h1 className="page-title">用户管理</h1>
        <div className="mt-4">
          <ErrorBox message="只有管理员可以访问用户管理" />
        </div>
      </Layout>
    );
  }

  return (
    <Layout>
      <Breadcrumb
        items={[
          { label: "首页", to: "/" },
          { label: "系统管理" },
          { label: "用户管理" },
        ]}
      />

      <header className="mt-2">
        <h1 className="page-title">用户管理</h1>
        <p className="page-desc">
          分配角色。新注册用户默认「后台用户」，需要提权才能审核或管理。
        </p>
      </header>

      {err && (
        <div className="mt-4">
          <ErrorBox message={err} />
        </div>
      )}

      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        {(["ADMIN", "OPERATOR", "EDITOR"] as const).map((r) => (
          <div key={r} className="card p-4">
            <div className="flex items-center gap-2">
              <RoleBadge role={r} />
              <span className="text-sm muted">
                {users.filter((u) => u.role === r).length} 人
              </span>
            </div>
            <div className="mt-2 text-xs muted">{ROLE_DESC[r]}</div>
          </div>
        ))}
      </div>

      <div className="mt-5 space-y-3">
        {loading ? (
          <SkeletonTable rows={5} cols={6} />
        ) : users.length === 0 ? (
          <Empty
            icon={<IconUsers size={26} />}
            text="还没有用户"
            hint="用户在前台注册后会自动出现在这里，管理员可在此提权"
            action={
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => void reload()}
              >
                重新加载
              </button>
            }
          />
        ) : (
          <>
            <div className="table-wrap">
              <table className="data-table">
                <caption className="sr-only">用户列表，可排序与调整角色</caption>
                <thead>
                  <tr>
                    <SortHeader
                      label="邮箱"
                      field="email"
                      sort={sort}
                      onSort={toggle}
                    />
                    <SortHeader
                      label="昵称"
                      field="nickname"
                      sort={sort}
                      onSort={toggle}
                    />
                    <SortHeader label="角色" field="role" sort={sort} onSort={toggle} />
                    <SortHeader
                      label="创建课程"
                      field="course_count"
                      sort={sort}
                      onSort={toggle}
                    />
                    <SortHeader
                      label="注册时间"
                      field="created_at"
                      sort={sort}
                      onSort={toggle}
                    />
                    <th scope="col" className="w-40">
                      调整角色
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((u) => {
                    const disabled = busyId === u.id;
                    return (
                      <tr key={u.id}>
                        <td className="font-mono text-xs">{u.email}</td>
                        <td>{u.nickname || "—"}</td>
                        <td>
                          <RoleBadge role={u.role} />
                        </td>
                        <td className="tabular-nums">{u.course_count ?? 0}</td>
                        <td className="text-xs muted">
                          {u.created_at
                            ? new Date(u.created_at).toLocaleDateString("zh-CN")
                            : "—"}
                        </td>
                        <td>
                          <select
                            value={u.role}
                            disabled={disabled}
                            onChange={(e) => void changeRole(u, e.target.value)}
                            className="select !w-auto !px-2 !py-1 text-xs"
                            aria-label={`调整 ${u.email} 的角色`}
                            aria-busy={disabled || undefined}
                          >
                            <option value="ADMIN">管理员</option>
                            <option value="OPERATOR">运营</option>
                            <option value="EDITOR">后台用户</option>
                          </select>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <Pagination
              page={currentPage}
              size={size}
              total={sorted.length}
              onPage={setPage}
              onSize={(s) => {
                setSize(s);
                setPage(1);
              }}
            />
          </>
        )}
      </div>

      <div
        className="mt-4 rounded-lg px-4 py-3 text-xs"
        style={{
          border: "1px solid rgba(217, 119, 6, 0.28)",
          background: "var(--color-warning-soft)",
          color: "var(--color-warning-strong)",
        }}
      >
        <div className="font-medium">规则说明</div>
        <ul className="mt-1 list-inside list-disc space-y-0.5">
          <li>不能修改自己的角色（防止误把自己降级后没人能改回来）</li>
          <li>系统至少保留一个管理员</li>
          <li>角色修改后对方立即生效（鉴权实时查库，不用重新登录）</li>
        </ul>
      </div>
    </Layout>
  );
}
