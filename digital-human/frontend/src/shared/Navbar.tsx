import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAppDispatch, useAppSelector } from "../store/hooks";
import { clearCredentials } from "../features/auth/authSlice";
import { useState } from "react";

const Navbar = () => {
  const { isAuthenticated, user } = useAppSelector((state) => state.auth);
  const dispatch = useAppDispatch();
  const navigate = useNavigate();
  const [isOpen, setIsOpen] = useState(false);

  const handleSignOut = () => {
    dispatch(clearCredentials());
    navigate("/");
  };

  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between px-4">
        <Link to="/" className="text-lg font-semibold text-brand">
          数字教育教学平台
        </Link>
        <button
          type="button"
          className="rounded-md p-2 text-slate-500 transition hover:bg-slate-100 sm:hidden"
          onClick={() => setIsOpen((prev) => !prev)}
          aria-label="菜单"
        >
          ☰
        </button>
        <nav className="hidden items-center gap-6 text-sm sm:flex">
          <NavLink
            to="/courses"
            className={({ isActive }) =>
              `font-medium transition ${
                isActive ? "text-brand" : "text-slate-600 hover:text-brand"
              }`
            }
          >
            课程中心
          </NavLink>
          <NavLink
            to="/learning"
            className={({ isActive }) =>
              `font-medium transition ${
                isActive ? "text-brand" : "text-slate-600 hover:text-brand"
              }`
            }
          >
            学习空间
          </NavLink>
          <NavLink
            to="/assistant"
            className={({ isActive }) =>
              `font-medium transition ${
                isActive ? "text-brand" : "text-slate-600 hover:text-brand"
              }`
            }
          >
            AI 助手
          </NavLink>
          <NavLink
            to="/my-videos"
            className={({ isActive }) =>
              `font-medium transition ${
                isActive ? "text-brand" : "text-slate-600 hover:text-brand"
              }`
            }
          >
            我的视频
          </NavLink>
          <div className="ml-4">
            {isAuthenticated ? (
              <div className="flex items-center gap-3 text-sm">
                <span className="text-slate-500">你好，{user?.nickname ?? user?.email}</span>
                <button
                  type="button"
                  onClick={handleSignOut}
                  className="rounded bg-slate-200 px-3 py-1 text-slate-700 transition hover:bg-slate-300"
                >
                  退出
                </button>
              </div>
            ) : (
              <div className="flex items-center gap-3">
                <Link to="/signin" className="text-sm text-brand hover:underline">
                  登录
                </Link>
                <Link
                  to="/signup"
                  className="rounded bg-brand px-3 py-1 text-sm text-white transition hover:bg-brand-dark"
                >
                  注册
                </Link>
              </div>
            )}
          </div>
        </nav>
      </div>
      {isOpen && <div className="fixed inset-0 z-40 bg-black/40 sm:hidden" onClick={() => setIsOpen(false)} />}
      <nav
        className={`fixed inset-x-0 top-16 z-50 origin-top transform bg-white px-5 py-4 shadow-soft transition sm:hidden ${
          isOpen ? "scale-y-100 opacity-100" : "pointer-events-none scale-y-95 opacity-0"
        }`}
      >
        <div className="flex flex-col gap-4 text-sm">
          <NavLink
            to="/courses"
            className={({ isActive }) => `font-medium ${isActive ? "text-brand" : "text-slate-600"}`}
            onClick={() => setIsOpen(false)}
          >
            课程中心
          </NavLink>
          <NavLink
            to="/learning"
            className={({ isActive }) => `font-medium ${isActive ? "text-brand" : "text-slate-600"}`}
            onClick={() => setIsOpen(false)}
          >
            学习空间
          </NavLink>
          <NavLink
            to="/assistant"
            className={({ isActive }) => `font-medium ${isActive ? "text-brand" : "text-slate-600"}`}
            onClick={() => setIsOpen(false)}
          >
            AI 助手
          </NavLink>
          <NavLink
            to="/my-videos"
            className={({ isActive }) => `font-medium ${isActive ? "text-brand" : "text-slate-600"}`}
            onClick={() => setIsOpen(false)}
          >
            我的视频
          </NavLink>
          <div className="border-t border-slate-200 pt-3">
            {isAuthenticated ? (
              <div className="flex flex-col gap-3">
                <span className="text-slate-500">你好，{user?.nickname ?? user?.email}</span>
                <button
                  type="button"
                  onClick={() => {
                    handleSignOut();
                    setIsOpen(false);
                  }}
                  className="rounded bg-slate-200 px-4 py-2 text-slate-700"
                >
                  退出
                </button>
              </div>
            ) : (
              <div className="flex flex-col gap-3">
                <Link
                  to="/signin"
                  className="rounded border border-brand px-4 py-2 text-center text-brand"
                  onClick={() => setIsOpen(false)}
                >
                  登录
                </Link>
                <Link
                  to="/signup"
                  className="rounded bg-brand px-4 py-2 text-center text-white"
                  onClick={() => setIsOpen(false)}
                >
                  注册
                </Link>
              </div>
            )}
          </div>
        </div>
      </nav>
    </header>
  );
};

export default Navbar;

