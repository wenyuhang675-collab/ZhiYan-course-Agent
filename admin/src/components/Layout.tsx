import { NavLink, useLocation } from "react-router-dom";
import { clearToken } from "../services/http";

const NAV = [
  { to: "/", label: "概览", exact: true },
  { to: "/groups", label: "大课程" },
  { to: "/courses", label: "课程" },
  { to: "/courses/new", label: "新建课程" },
  { to: "/jobs", label: "解析任务" },
];

export default function Layout({ children }: { children: React.ReactNode }) {
  const loc = useLocation();

  return (
    <div className="min-h-screen flex">
      {/* 侧边栏 */}
      <aside className="w-56 shrink-0 bg-slate-900 text-slate-100 flex flex-col">
        <div className="px-5 py-5 border-b border-slate-700">
          <div className="text-lg font-semibold">知言后台</div>
          <div className="text-xs text-slate-400 mt-0.5">Zhiyan Admin</div>
        </div>

        <nav className="flex-1 py-3">
          {NAV.map((item) => {
            // /courses/new 是 /courses 的子路径，用精确匹配避免两项同时高亮
            const active = item.exact
              ? loc.pathname === item.to
              : item.to === "/courses"
                ? loc.pathname === "/courses" ||
                  (loc.pathname.startsWith("/courses/") &&
                    !loc.pathname.startsWith("/courses/new"))
                : loc.pathname === item.to ||
                  loc.pathname.startsWith(item.to + "/");
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={`block px-5 py-2.5 text-sm transition-colors ${
                  active
                    ? "bg-blue-600 text-white"
                    : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`}
              >
                {item.label}
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-700">
          <button
            onClick={() => {
              clearToken();
              window.location.href = "/login";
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
