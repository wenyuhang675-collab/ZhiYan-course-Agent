import { Link } from "react-router-dom";
import { useMemo } from "react";
import { useGetCoursesQuery, useGetLearningCoursesQuery } from "../services/courseApi";
import { ArrowRightIcon, BookIcon, PlayIcon } from "../shared/icons";
import { EmptyState, Skeleton, btnPrimary } from "../shared/ui";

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
    return (
      <div className="space-y-6" aria-busy="true">
        <span className="sr-only">学习数据加载中</span>
        <Skeleton className="h-9 w-40" />
        <div className="grid gap-4 sm:grid-cols-2">
          {Array.from({ length: 4 }).map((_, index) => (
            <Skeleton key={index} className="h-32 w-full" />
          ))}
        </div>
      </div>
    );
  }

  if (!learningCourses?.length) {
    return (
      <div className="space-y-6">
        <header className="space-y-1">
          <p className="text-xs font-semibold uppercase tracking-wide text-accent">学习中心</p>
          <h1 className="text-2xl font-semibold text-foreground sm:text-3xl">我的学习</h1>
        </header>
        <EmptyState
          icon={<BookIcon className="h-6 w-6" />}
          title="还没有加入课程"
          description="去课程中心开始学习吧。加入后，观看进度会自动同步到这里。"
          action={
            <Link to="/courses" className={btnPrimary}>
              浏览课程
              <ArrowRightIcon className="h-4 w-4" aria-hidden="true" />
            </Link>
          }
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <p className="text-xs font-semibold uppercase tracking-wide text-accent">学习中心</p>
        <h1 className="text-2xl font-semibold text-foreground sm:text-3xl">我的学习</h1>
        <p className="text-sm text-muted-foreground">
          共 {learningCourses.length} 门课程进行中，从上次的位置继续。
        </p>
      </header>

      <div className="grid gap-4 sm:grid-cols-2">
        {learningCourses.map((item) => {
          const courseInfo = courseMap.get(item.courseId);
          const percent = Math.round(item.progress * 100);
          const isDone = percent >= 100;
          return (
            <article
              key={item.courseId}
              className="flex flex-col gap-4 rounded-xl border border-border bg-card p-5 transition-[box-shadow,border-color] duration-base ease-out hover:border-secondary/40 hover:shadow-soft"
            >
              <div className="flex items-start gap-3">
                <div className="h-14 w-20 shrink-0 overflow-hidden rounded-md bg-muted">
                  {courseInfo?.coverUrl ? (
                    <img
                      src={courseInfo.coverUrl}
                      alt=""
                      loading="lazy"
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-full items-center justify-center text-muted-foreground">
                      <PlayIcon className="h-4 w-4" aria-hidden="true" />
                    </div>
                  )}
                </div>
                <div className="min-w-0 flex-1">
                  <h2 className="truncate text-base font-semibold text-foreground">
                    {courseInfo?.title ?? `课程 ${item.courseId}`}
                  </h2>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {isDone ? "已完成" : percent === 0 ? "尚未开始" : "学习中"}
                  </p>
                </div>
              </div>

              <div>
                <div className="mb-1.5 flex items-center justify-between text-xs text-muted-foreground">
                  <span>学习进度</span>
                  <span className="font-medium tabular-nums text-foreground">{percent}%</span>
                </div>
                <div
                  className="h-1.5 w-full overflow-hidden rounded-full bg-muted"
                  role="progressbar"
                  aria-label={`${courseInfo?.title ?? "课程"} 学习进度`}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={percent}
                >
                  <div
                    className="h-full rounded-full bg-accent transition-[width] duration-base ease-out"
                    style={{ width: `${percent}%` }}
                  />
                </div>
              </div>

              <Link
                to={`/player/${item.courseId}`}
                className="inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-lg bg-accent px-4 text-sm font-semibold text-accent-foreground transition-colors duration-fast ease-out hover:bg-accent-hover"
              >
                <PlayIcon className="h-4 w-4" aria-hidden="true" />
                {isDone ? "重新观看" : percent === 0 ? "开始学习" : "继续学习"}
              </Link>
            </article>
          );
        })}
      </div>
    </div>
  );
};

export default LearningCenterPage;
