import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { clearToken } from "../services/http";
import { ROLE_LABEL, clearRole, currentRole } from "../services/auth";

type NavItem = {
  to: string;
  label: string;
  exact?: boolean;
  /** 需要哪些角色才能看到（不填=所有后台角色可见） */
  roles?: string[];
};

const NAV: NavItem[] = [
  { to: "/", label: "概览", exact: true },
  { to: "/review", label: "内容审核", roles: ["ADMIN", "OPERATOR"] },
  { to: "/groups", label: "大课程" },
  { to: "/courses", label: "课程" },
  { to: "/courses/new", label: "新建课程" },
  { to: "/jobs", label: "解析任务" },
  { to: "/users", label: "用户管理", roles: ["ADMIN"] },
];

export default function Layout({ children }: { children: React.ReactNode }) {
  const loc = useLocation();
  const nav = useNavigate();
  const role = (currentRole() ?? "").toUpperCase();

  const visible = NAV.filter((item) => {
    if (!item.roles) return true;
    return item.roles.includes(role);
  });

  function isActive(item: NavItem): boolean {
    if (item.exact) {
      return loc.pathname === item.to;
    }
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
    <div className="min-h-screen flex">
      {/* 侧边栏 */}
      <aside className="w-56 shrink-0 bg-slate-900 text-slate-100 flex flex-col">
        <div className="px-5 py-5 border-b border-slate-700">
          <div className="text-lg font-semibold">知言后台</div>
          <div className="mt-1 flex items-center gap-2 text-xs text-slate-400">
            <span>Zhiyan Admin</span>
            {role && (
              <span className="rounded bg-slate-700 px-1.5 py-0.5 text-slate-200">
                {ROLE_LABEL[role] ?? role}
              </span>
            )}
          </div>
        </div>

        <nav className="flex-1 py-3">
          {visible.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={`block px-5 py-2.5 text-sm transition-colors ${
                isActive(item)
                  ? "bg-blue-600 text-white"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              }`}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-700">
          <button
            onClick={() => {
              clearToken();
              clearRole();
              nav("/login", { replace: true });
            }}
            className="w-full text-sm text-slate-300 hover:text-white text-left"
          >
            退出登录
          </button>
        </div>
      </aside>

      {/* 主内容 */}
      <main className="flex-1 min-w-0">
        <div className="max-w-6xl mx-auto px-6 py-8">{children}</div>
      </main>
    </div>
  );
}
