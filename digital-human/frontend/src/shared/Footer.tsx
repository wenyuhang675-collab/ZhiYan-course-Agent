const Footer = () => {
  return (
    <footer className="border-t border-slate-200 bg-white">
      <div className="mx-auto flex w-full max-w-6xl flex-col items-center justify-between gap-2 px-4 py-6 text-xs text-slate-500 sm:flex-row">
        <span>© {new Date().getFullYear()} 数字教育教学平台</span>
        <div className="flex flex-wrap items-center justify-center gap-3 text-slate-400">
          <span>让数字人陪伴每一次高效学习</span>
          <a
            className="text-brand transition hover:text-brand-dark"
          >
            联系我们
          </a>
        </div>
      </div>
    </footer>
  );
};

export default Footer;

