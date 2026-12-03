import { Link } from "react-router-dom";
import { useMemo } from "react";
import { useGetCoursesQuery, useGetLearningCoursesQuery } from "../services/courseApi";

const LearningCenterPage = () => {
  const { data: learningCourses, isLoading } = useGetLearningCoursesQuery();
  const { data: allCourses } = useGetCoursesQuery();

  const courseMap = useMemo(() => {
    const map = new Map<string, { title: string; coverUrl: string }>();
    allCourses?.forEach((course) => {
      map.set(course.id, { title: course.title, coverUrl: course.coverUrl });
    });
    return map;
  }, [allCourses]);

  if (isLoading) {
    return <div className="text-sm text-slate-500">加载学习数据...</div>;
  }

  if (!learningCourses?.length) {
    return (
      <div className="space-y-4 rounded-3xl bg-white p-6 text-center shadow-soft">
        <h2 className="text-lg font-semibold text-slate-800">还没有加入课程</h2>
        <p className="text-sm text-slate-500">去课程中心挑选一个喜欢的数字人课程吧！</p>
        <Link
          to="/courses"
          className="inline-flex items-center justify-center rounded-full bg-brand px-5 py-2 text-sm font-semibold text-white transition hover:bg-brand-dark"
        >
          浏览课程
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <span className="text-xs uppercase tracking-wide text-brand">学习中心</span>
        <h1 className="text-2xl font-semibold text-slate-800">我的学习</h1>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        {learningCourses.map((item) => {
          const courseInfo = courseMap.get(item.courseId);
          return (
            <div
              key={item.courseId}
              className="flex flex-col gap-4 rounded-2xl bg-white p-5 shadow-soft transition hover:-translate-y-1 hover:shadow-lg"
            >
              <div>
                <h2 className="text-lg font-semibold text-slate-800 truncate">
                  {courseInfo?.title ?? `课程 ${item.courseId}`}
                </h2>
                <div className="mt-2 flex items-center gap-2 text-xs text-slate-500">
                  <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full bg-brand"
                      style={{ width: `${Math.round(item.progress * 100)}%` }}
                    />
                  </div>
                  <span>{Math.round(item.progress * 100)}%</span>
                </div>
              </div>
              <Link
                to={`/player/${item.courseId}`}
                className="inline-flex items-center justify-center rounded-full bg-brand px-4 py-2 text-sm font-semibold text-white transition hover:bg-brand-dark"
              >
                继续学习
              </Link>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default LearningCenterPage;

