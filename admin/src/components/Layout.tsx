/**
 * 后台外壳：侧边栏导航 + 主内容区。
 *
 * 规范 §9.3：
 *  - 当前项 = 背景色 + 左侧 3px 色条
 *  - 分组标题（内容管理 / 系统）
 *  - 可折叠为纯图标，hover 显示 tooltip
 *  - 角色无权限的项直接隐藏（不置灰）
 */
import { useEffect, useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { clearToken } from "../services/http";
import { ROLE_LABEL, clearRole, currentRole } from "../services/auth";
import {
  IconBook,
  IconChevronsLeft,
  IconChevronsRight,
  IconDashboard,
  IconJobs,
  IconLayers,
  IconLogout,
  IconMenu,
  IconPlusCircle,
  IconReview,
  IconUsers,
} from "./Icons";

type NavItem = {
  to: string;
  label: string;
  exact?: boolean;
  icon: (p: { size?: number }) => JSX.Element;
  /** 需要哪些角色才能看到（不填 = 所有后台角色可见） */
  roles?: string[];
};

type NavGroup = { title: string; items: NavItem[] };

const NAV: NavGroup[] = [
  {
    title: "总览",
    items: [
      { to: "/", label: "概览", exact: true, icon: IconDashboard },
    ],
  },
  {
    title: "内容管理",
    items: [
      { to: "/review", label: "内容审核", icon: IconReview, roles: ["ADMIN", "OPERATOR"] },
      { to: "/groups", label: "大课程", icon: IconLayers },
      { to: "/courses", label: "课程", icon: IconBook },
      { to: "/courses/new", label: "新建课程", icon: IconPlusCircle, exact: true },
    ],
  },
  {
    title: "系统",
    items: [
      { to: "/jobs", label: "解析任务", icon: IconJobs },
      { to: "/users", label: "用户管理", icon: IconUsers, roles: ["ADMIN"] },
    ],
  },
];

const COLLAPSE_KEY = "zhiyan_admin_sidebar_collapsed";

export default function Layout({ children }: { children: React.ReactNode }) {
  const loc = useLocation();
  const nav = useNavigate();
  const role = (currentRole() ?? "").toUpperCase();

  const [collapsed, setCollapsed] = useState<boolean>(
    () => localStorage.getItem(COLLAPSE_KEY) === "1"
  );
  /** 窄屏抽屉（<1024px） */
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    setDrawerOpen(false);
  }, [loc.pathname]);

  function toggleCollapse() {
    setCollapsed((v) => {
      const next = !v;
      localStorage.setItem(COLLAPSE_KEY, next ? "1" : "0");
      return next;
    });
  }

  const visibleGroups = NAV.map((g) => ({
    ...g,
    items: g.items.filter((item) => !item.roles || item.roles.includes(role)),
  })).filter((g) => g.items.length > 0);

  function isActive(item: NavItem): boolean {
    if (item.exact) return loc.pathname === item.to;
    // /courses/new 是 /courses 的子路径，避免两项同时高亮
    if (item.to === "/courses") {
      return (
        loc.pathname === "/courses" ||
        (loc.pathname.startsWith("/courses/") &&
          !loc.pathname.startsWith("/courses/new"))
      );
    }
    return loc.pathname === item.to || loc.pathname.startsWith(item.to + "/");
  }

  return (
    <div className="app-shell">
      {/* 窄屏遮罩 */}
      {drawerOpen && (
        <button
          type="button"
          className="sidebar-backdrop"
          aria-label="关闭导航"
          onClick={() => setDrawerOpen(false)}
        />
      )}

      <aside
        className={`sidebar ${collapsed ? "is-collapsed" : ""} ${
          drawerOpen ? "is-open" : ""
        }`}
        aria-label="后台导航"
      >
        <div className="sidebar-head">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[var(--color-accent)] text-[var(--color-on-accent)]">
            <span className="text-sm font-bold">知</span>
          </div>
          {!collapsed && (
            <div className="sidebar-brand sidebar-brand-text">
              <div className="text-[15px] font-semibold text-[var(--color-sidebar-title)]">
                知言后台
              </div>
              <div className="mt-0.5 flex items-center gap-1.5 text-[11px] text-[var(--color-sidebar-muted)]">
                <span>Zhiyan Admin</span>
                {role && (
                  <span className="badge badge-muted !border-[var(--color-sidebar-border)] !bg-[var(--color-sidebar-active)] !px-1.5 !text-[10px] !text-[var(--color-sidebar-foreground)]">
                    {ROLE_LABEL[role] ?? role}
                  </span>
                )}
              </div>
            </div>
          )}
          <button
            type="button"
            className="side-btn shrink-0"
            onClick={toggleCollapse}
            aria-label={collapsed ? "展开侧边栏" : "折叠侧边栏"}
            title={collapsed ? "展开侧边栏" : "折叠侧边栏"}
          >
            {collapsed ? <IconChevronsRight size={16} /> : <IconChevronsLeft size={16} />}
          </button>
        </div>

        <nav className="sidebar-nav">
          {visibleGroups.map((group, gi) => (
            <div key={group.title}>
              {gi > 0 && <div className="nav-group is-divider" aria-hidden="true" />}
              {!collapsed && <div className="nav-group">{group.title}</div>}
              {group.items.map((item) => {
                const active = isActive(item);
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.exact}
                    className={`nav-item ${active ? "is-active" : ""}`}
                    aria-current={active ? "page" : undefined}
                  >
                    <span className="shrink-0" aria-hidden="true">
                      <Icon size={17} />
                    </span>
                    {!collapsed && (
                      <span className="nav-label truncate">{item.label}</span>
                    )}
                    {collapsed && <span className="nav-tip">{item.label}</span>}
                  </NavLink>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="sidebar-foot">
          <button
            type="button"
            className={`nav-item ${collapsed ? "justify-center" : ""}`}
            style={{ margin: 0, width: "100%" }}
            onClick={() => {
              clearToken();
              clearRole();
              nav("/login", { replace: true });
            }}
            title="退出登录"
            aria-label="退出登录"
          >
            <span className="shrink-0" aria-hidden="true">
              <IconLogout size={17} />
            </span>
            {!collapsed && <span className="nav-label">退出登录</span>}
            {collapsed && <span className="nav-tip">退出登录</span>}
          </button>
        </div>
      </aside>

      <div className="main-col">
        {/* 窄屏顶部栏 */}
        <div className="mobile-bar sticky top-0 z-30 items-center gap-3 border-b border-[var(--color-border)] bg-[var(--color-card)] px-4 py-2.5 lg:hidden">
          <button
            type="button"
            className="btn btn-secondary btn-sm btn-icon"
            aria-label="打开导航菜单"
            onClick={() => setDrawerOpen(true)}
          >
            <IconMenu size={17} />
          </button>
          <span className="text-sm font-medium">知言后台</span>
        </div>

        <main className="min-w-0 flex-1">
          <div className="page-container">{children}</div>
        </main>
      </div>
    </div>
  );
}
