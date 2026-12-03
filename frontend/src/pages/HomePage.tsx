import { Link } from "react-router-dom";
import { useGetCoursesQuery } from "../services/courseApi";
import CourseGrid from "../shared/CourseGrid";

const HomePage = () => {
  const { data: courses, isLoading } = useGetCoursesQuery();
  const featuredCourses = courses?.slice(0, 3) ?? [];

  return (
    <div className="space-y-12">
      <section className="overflow-hidden rounded-3xl bg-gradient-to-r from-brand to-brand-dark px-6 py-14 text-white shadow-soft sm:px-10 lg:px-16">
        <div className="mx-auto flex max-w-5xl flex-col items-center gap-8 text-center sm:flex-row sm:text-left">
          <div className="flex-1 space-y-4">
            <span className="inline-flex items-center rounded-full bg-white/15 px-4 py-1 text-xs uppercase tracking-wide text-white/80">
              AI 数字人教学
            </span>
            <h1 className="text-3xl font-semibold sm:text-4xl lg:text-5xl">
              数字人讲解，让学习更有温度
            </h1>
            <p className="text-sm leading-relaxed text-white/90 sm:text-base">
              体验沉浸式在线课堂，随时随地掌握知识，学习进度在多端实时同步。
            </p>
            <div className="mt-6 flex flex-col gap-3 sm:flex-row">
              <Link
                to="/courses"
                className="rounded-full bg-white px-6 py-2 text-sm font-semibold text-brand shadow transition hover:-translate-y-0.5 hover:shadow-lg"
              >
                浏览课程
              </Link>
              <Link
                to="/signup"
                className="rounded-full border border-white/70 px-6 py-2 text-sm font-semibold text-white transition hover:bg-white/10"
              >
                立即体验
              </Link>
            </div>
          </div>
          <div className="relative flex-1">
            <div className="mx-auto max-w-xs rounded-2xl border border-white/20 bg-white/10 p-4 backdrop-blur">
              <div className="aspect-video w-full overflow-hidden rounded-xl border border-white/30 bg-black/40">
                <div className="flex h-full items-center justify-center text-white/60">
                  数字人讲解预览
                </div>
              </div>
              <p className="mt-3 text-xs text-white/80">
                自适应课程推荐 · 数据驱动学习建议 · 高清流畅播放
              </p>
            </div>
          </div>
        </div>
      </section>

      <section>
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-semibold text-slate-800">精选课程</h2>
          <Link to="/courses" className="text-sm text-blue-600">
            查看全部
          </Link>
        </div>
        <CourseGrid courses={featuredCourses} isLoading={isLoading} />
      </section>
    </div>
  );
};

export default HomePage;

