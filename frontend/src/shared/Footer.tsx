import { Link } from "react-router-dom";

const Footer = () => {
  return (
    <footer className="border-t border-border bg-card">
      <div className="mx-auto flex w-full max-w-6xl flex-col items-center justify-between gap-3 px-4 py-6 text-xs text-muted-foreground sm:flex-row sm:px-6 lg:px-10">
        <span>© {new Date().getFullYear()} 知言学习平台</span>
        <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-2">
          <span>让每次学习都更高效</span>
          <Link
            to="/assistant"
            className="transition-colors duration-fast ease-out hover:text-accent"
          >
            问题反馈
          </Link>
        </div>
      </div>
    </footer>
  );
};

export default Footer;
