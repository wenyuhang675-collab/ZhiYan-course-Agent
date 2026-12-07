import { Outlet, useLocation } from "react-router-dom";
import Navbar from "../shared/Navbar";
import Footer from "../shared/Footer";

const MainLayout = () => {
  const { pathname } = useLocation();
  // 播放页要并排放「大视频 + 助手」，6xl 装不下会把视频挤扁；
  // 这里给它更宽的画布，其余页面保持阅读友好的 6xl。
  const isWide = pathname.startsWith("/player");

  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      {/* 跳到主内容：键盘/屏幕阅读器用户不必逐个 Tab 过导航 */}
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-accent focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-accent-foreground"
      >
        跳到主要内容
      </a>
      <Navbar />
      <main id="main-content" className="flex-1 px-4 py-6 sm:px-6 lg:px-10 lg:py-8">
        <div className={`mx-auto w-full ${isWide ? "max-w-[1600px]" : "max-w-6xl"}`}>
          <Outlet />
        </div>
      </main>
      <Footer />
    </div>
  );
};

export default MainLayout;
