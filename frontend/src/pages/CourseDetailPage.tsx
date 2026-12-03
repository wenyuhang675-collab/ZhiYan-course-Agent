import { Link, useNavigate, useParams } from "react-router-dom";
import { useGetCourseByIdQuery, useJoinCourseMutation } from "../services/courseApi";
import { useAppSelector } from "../store/hooks";
import { ArrowRightIcon, ClockIcon, ChevronRightIcon, PlayIcon, UserIcon } from "../shared/icons";
import { Skeleton, Spinner, btnPrimary, btnSecondary } from "../shared/ui";

const CourseDetailPage = () => {
  const { courseId = "" } = useParams();
  const navigate = useNavigate();
  const { isAuthenticated } = useAppSelector((state) => state.auth);
  const { data: course, isLoading } = useGetCourseByIdQuery(courseId, { skip: !courseId });
  const [joinCourse, { isLoading: joining }] = useJoinCourseMutation();

  const fallbackSection = course?.sections?.[0];
  const videoUrl = course?.videoUrl ?? fallbackSection?.videoUrl ?? "";
  const durationMinutes = Math.round(course?.duration ?? fallbackSection?.duration ?? 0);
  const durationLabel = durationMinutes > 0 ? `${durationMinutes} 分钟` : "时长未知";

  const handleJoin = async () => {
    if (!isAuthenticated) {
      navigate("/signin");
      return;
    }
    try {
      await joinCourse({ courseId }).unwrap();
      navigate(`/player/${courseId}`);
    } catch {
      // 加入失败停留在详情页，用户可重试
    }
  };

  if (isLoading) {
    return (
      <div className="space-y-5" aria-busy="true">
        <span className="sr-only">课程详情加载中</span>
        <Skeleton className="h-64 w-full" />
        <Skeleton className="aspect-video w-full" />
      </div>
    );
  }

  if (!course) {
    return (
      <div className="rounded-xl border border-border bg-card px-6 py-16 text-center">
        <p className="text-base font-semibold text-foreground">没有找到这门课程</p>
        <p className="mt-1.5 text-sm text-muted-foreground">课程可能已下架，或者链接不正确。</p>
        <Link to="/courses" className={`${btnPrimary} mt-5`}>
          返回课程中心
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <nav aria-label="面包屑" className="text-xs text-muted-foreground">
        <ol className="flex flex-wrap items-center gap-1.5">
          <li>
            <Link to="/courses" className="transition-colors duration-fast hover:text-accent">
              课程中心
            </Link>
          </li>
          <li aria-hidden="true">/</li>
          <li className="truncate text-foreground" aria-current="page">
            {course.title}
          </li>
        </ol>
      </nav>

      <section className="grid gap-6 rounded-xl border border-border bg-card p-5 sm:p-6 md:grid-cols-[280px_minmax(0,1fr)]">
        <div className="overflow-hidden rounded-lg bg-muted">
          {course.coverUrl ? (
            <img
              src={course.coverUrl}
              alt={`${course.title} 课程封面`}
              className="aspect-video h-full w-full object-cover md:aspect-auto"
            />
          ) : (
            <div className="flex aspect-video items-center justify-center text-muted-foreground md:aspect-auto md:h-full">
              <PlayIcon className="h-8 w-8" aria-hidden="true" />
            </div>
          )}
        </div>

        <div className="space-y-4">
          <div className="space-y-2.5">
            {course.category && (
              <span className="inline-flex items-center rounded-md bg-accent-soft px-2.5 py-1 text-xs font-medium text-accent">
                {course.category}
              </span>
            )}
            <h1 className="text-2xl font-semibold text-foreground sm:text-3xl">{course.title}</h1>
            {course.description && (
              <p className="text-sm leading-relaxed text-muted-foreground">{course.description}</p>
            )}
          </div>

          <dl className="flex flex-wrap gap-x-5 gap-y-2 text-sm text-muted-foreground">
            <div className="inline-flex items-center gap-1.5">
              <UserIcon className="h-4 w-4" aria-hidden="true" />
              <dt>讲师</dt>
              <dd className="font-medium text-foreground">{course.teacher || "待定"}</dd>
            </div>
            {course.level && (
              <div className="inline-flex items-center gap-1.5">
                <dt>级别</dt>
                <dd className="font-medium text-foreground">{course.level}</dd>
              </div>
            )}
            <div className="inline-flex items-center gap-1.5">
              <ClockIcon className="h-4 w-4" aria-hidden="true" />
              <dt>时长</dt>
              <dd className="font-medium text-foreground">{durationLabel}</dd>
            </div>
            {!!course.sections?.length && (
              <div className="inline-flex items-center gap-1.5">
                <dt>章节</dt>
                <dd className="font-medium text-foreground">{course.sections.length} 节</dd>
              </div>
            )}
          </dl>

          <div className="flex flex-col gap-3 pt-1 sm:flex-row">
            <button
              type="button"
              onClick={handleJoin}
              disabled={joining}
              className={btnPrimary}
            >
              {joining ? (
                <>
                  <Spinner className="h-4 w-4" />
                  加入中
                </>
              ) : (
                <>
                  加入学习
                  <ArrowRightIcon className="h-4 w-4" aria-hidden="true" />
                </>
              )}
            </button>
            <Link to={`/player/${course.id}`} className={btnSecondary}>
              <PlayIcon className="h-4 w-4" aria-hidden="true" />
              立即观看
            </Link>
          </div>
        </div>
      </section>

      <section
        aria-labelledby="detail-preview-heading"
        className="rounded-xl border border-border bg-card p-3 sm:p-4"
      >
        <h2
          id="detail-preview-heading"
          className="mb-3 px-1 text-sm font-semibold text-foreground"
        >
          课程预览
        </h2>
        <div className="aspect-video w-full overflow-hidden rounded-lg bg-black">
          {videoUrl ? (
            <video
              className="h-full w-full"
              controls
              preload="metadata"
              poster={course.coverUrl}
              src={videoUrl}
            >
              你的浏览器不支持视频播放。
            </video>
          ) : (
            <div className="flex h-full flex-col items-center justify-center gap-2 text-muted-foreground">
              <PlayIcon className="h-8 w-8" aria-hidden="true" />
              <p className="text-xs">暂未上传预览视频</p>
            </div>
          )}
        </div>
        <p className="mt-3 px-1 text-xs leading-relaxed text-muted-foreground">
          加入学习后，观看进度会自动记录，下次可从学习中心继续。
        </p>
      </section>

      {!!course.sections?.length && (
        <section
          aria-labelledby="detail-sections-heading"
          className="rounded-xl border border-border bg-card"
        >
          <h2 id="detail-sections-heading" className="border-b border-border px-5 py-3.5 text-sm font-semibold text-foreground">
            课程章节
          </h2>
          <ol className="divide-y divide-border">
            {course.sections.map((section, index) => (
              <li key={section.id} className="flex items-center gap-3 px-5 py-3">
                <span
                  className="flex h-6 w-6 shrink-0 items-center justify-center rounded bg-muted text-xs font-semibold text-muted-foreground"
                  aria-hidden="true"
                >
                  {index + 1}
                </span>
                <span className="min-w-0 flex-1 truncate text-sm text-foreground">
                  {section.title || `第 ${index + 1} 节`}
                </span>
                {section.duration > 0 && (
                  <span className="shrink-0 text-xs tabular-nums text-muted-foreground">
                    {Math.round(section.duration)} 分钟
                  </span>
                )}
              </li>
            ))}
          </ol>
          <div className="border-t border-border px-5 py-3">
            <Link
              to={`/player/${course.id}`}
              className="inline-flex items-center gap-1 text-sm font-medium text-accent transition-colors duration-fast hover:text-accent-hover"
            >
              进入播放页
              <ChevronRightIcon className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </section>
      )}
    </div>
  );
};

export default CourseDetailPage;
