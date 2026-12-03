import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useAppDispatch, useAppSelector } from "../store/hooks";
import { clearCredentials } from "../features/auth/authSlice";
import { useEffect, useState } from "react";
import { CloseIcon, LogoutIcon, MenuIcon, SparkIcon, UserIcon } from "./icons";

const NAV_ITEMS = [
  { to: "/courses", label: "课程中心" },
  { to: "/learning", label: "学习空间" },
  { to: "/assistant", label: "AI 助手" }
];

const Navbar = () => {
  const { isAuthenticated, user } = useAppSelector((state) => state.auth);
  const dispatch = useAppDispatch();
  const navigate = useNavigate();
  const location = useLocation();
  const [isOpen, setIsOpen] = useState(false);

  // 路由变化时收起移动端菜单，避免跳转后菜单还盖着页面
  useEffect(() => {
    setIsOpen(false);
  }, [location.pathname]);

  // Esc 关闭移动菜单（键盘用户必须有退出口）
  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setIsOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen]);

  const handleSignOut = () => {
    dispatch(clearCredentials());
    setIsOpen(false);
    navigate("/");
  };

  const desktopLinkClass = ({ isActive }: { isActive: boolean }) =>
    `relative inline-flex min-h-[44px] items-center px-1 text-sm font-medium transition-colors duration-fast ease-out ${
      isActive
        ? "text-accent after:absolute after:inset-x-0 after:-bottom-px after:h-0.5 after:rounded-full after:bg-accent"
        : "text-muted-foreground hover:text-foreground"
    }`;

  const mobileLinkClass = ({ isActive }: { isActive: boolean }) =>
    `flex min-h-[44px] items-center justify-between rounded-lg px-3 text-sm font-medium transition-colors duration-fast ease-out ${
      isActive
        ? "bg-accent-soft text-accent"
        : "text-muted-foreground hover:bg-muted hover:text-foreground"
    }`;

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-card/95 backdrop-blur">
      <div className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-10">
        {/* 品牌：图标 + 文字，标题层级用 span 避免与页面 h1 冲突 */}
        <Link
          to="/"
          className="inline-flex min-h-[44px] items-center gap-2 text-base font-semibold text-foreground transition-colors duration-fast ease-out hover:text-accent"
        >
          <span
            className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent text-accent-foreground"
            aria-hidden="true"
          >
            <SparkIcon className="h-4 w-4" />
          </span>
          <span className="whitespace-nowrap">知言学习</span>
        </Link>

        {/* 桌面导航 */}
        <nav aria-label="主导航" className="hidden items-center gap-7 sm:flex">
          {NAV_ITEMS.map((item) => (
            <NavLink key={item.to} to={item.to} className={desktopLinkClass}>
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="flex items-center gap-2">
          {/* 账户区（桌面） */}
          <div className="hidden items-center gap-3 sm:flex">
            {isAuthenticated ? (
              <>
                <span className="inline-flex max-w-[12rem] items-center gap-1.5 truncate text-sm text-muted-foreground">
                  <UserIcon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span className="truncate">{user?.nickname || user?.email || "已登录"}</span>
                </span>
                <button
                  type="button"
                  onClick={handleSignOut}
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg border border-border px-3 text-sm font-medium text-muted-foreground transition-colors duration-fast ease-out hover:border-destructive hover:text-destructive"
                >
                  <LogoutIcon className="h-4 w-4" aria-hidden="true" />
                  退出
                </button>
              </>
            ) : (
              <>
                <Link
                  to="/signin"
                  className="inline-flex min-h-[36px] items-center rounded-lg px-3 text-sm font-medium text-muted-foreground transition-colors duration-fast ease-out hover:text-foreground"
                >
                  登录
                </Link>
                <Link
                  to="/signup"
                  className="inline-flex min-h-[36px] items-center rounded-lg bg-accent px-3.5 text-sm font-semibold text-accent-foreground transition-colors duration-fast ease-out hover:bg-accent-hover"
                >
                  注册
                </Link>
              </>
            )}
          </div>

          {/* 汉堡按钮：移动端 */}
          <button
            type="button"
            onClick={() => setIsOpen((prev) => !prev)}
            aria-expanded={isOpen}
            aria-controls="mobile-nav"
            aria-label={isOpen ? "关闭菜单" : "打开菜单"}
            className="inline-flex h-11 w-11 items-center justify-center rounded-lg border border-border text-muted-foreground transition-colors duration-fast ease-out hover:border-accent hover:text-accent sm:hidden"
          >
            {isOpen ? <CloseIcon className="h-5 w-5" /> : <MenuIcon className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* 移动端抽屉：直接展开在头部下方，不使用 fixed 遮罩，减少层级混乱 */}
      <div
        id="mobile-nav"
        hidden={!isOpen}
        className="border-t border-border bg-card px-4 pb-4 pt-2 sm:hidden"
      >
        <nav aria-label="移动端导航" className="flex flex-col gap-1">
          {NAV_ITEMS.map((item) => (
            <NavLink key={item.to} to={item.to} className={mobileLinkClass}>
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="mt-3 space-y-2 border-t border-border pt-3">
          {isAuthenticated ? (
            <>
              <p className="flex items-center gap-1.5 px-3 text-sm text-muted-foreground">
                <UserIcon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span className="truncate">{user?.nickname || user?.email || "已登录"}</span>
              </p>
              <button
                type="button"
                onClick={handleSignOut}
                className="inline-flex min-h-[44px] w-full items-center justify-center gap-1.5 rounded-lg border border-border text-sm font-medium text-muted-foreground transition-colors duration-fast ease-out hover:border-destructive hover:text-destructive"
              >
                <LogoutIcon className="h-4 w-4" aria-hidden="true" />
                退出登录
              </button>
            </>
          ) : (
            <>
              <Link
                to="/signin"
                className="inline-flex min-h-[44px] w-full items-center justify-center rounded-lg border border-border text-sm font-semibold text-foreground transition-colors duration-fast ease-out hover:border-accent hover:text-accent"
              >
                登录
              </Link>
              <Link
                to="/signup"
                className="inline-flex min-h-[44px] w-full items-center justify-center rounded-lg bg-accent text-sm font-semibold text-accent-foreground transition-colors duration-fast ease-out hover:bg-accent-hover"
              >
                注册
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
};

export default Navbar;
