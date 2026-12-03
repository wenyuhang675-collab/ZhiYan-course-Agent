import { Link, useNavigate } from "react-router-dom";
import { CourseDto, useJoinCourseMutation } from "../services/courseApi";
import { useAppSelector } from "../store/hooks";
import { useState } from "react";
import { ClockIcon, PlayIcon, UserIcon } from "./icons";
import { Spinner } from "./ui";

interface Props {
  course: CourseDto;
}

const CourseCard = ({ course }: Props) => {
  const { isAuthenticated } = useAppSelector((state) => state.auth);
  const [isJoining, setIsJoining] = useState(false);
  const navigate = useNavigate();
  const [joinCourse] = useJoinCourseMutation();

  const durationMinutes = Math.round(course.duration ?? course.sections?.[0]?.duration ?? 0);
  const durationLabel = durationMinutes > 0 ? `约 ${durationMinutes} 分钟` : "时长未知";

  const handleJoin = async () => {
    if (!isAuthenticated) {
      navigate("/signin");
      return;
    }
    try {
      setIsJoining(true);
      await joinCourse({ courseId: course.id }).unwrap();
      navigate(`/player/${course.id}`);
    } catch {
      // 失败不打断浏览：按钮恢复可点，用户可重试
    } finally {
      setIsJoining(false);
    }
  };

  return (
    <article className="group flex h-full flex-col overflow-hidden rounded-xl border border-border bg-card transition-[box-shadow,transform,border-color] duration-base ease-out hover:-translate-y-0.5 hover:border-secondary/40 hover:shadow-lift focus-within:border-accent">
      <div className="relative aspect-[16/9] w-full overflow-hidden bg-muted">
        {course.coverUrl ? (
          <img
            src={course.coverUrl}
            alt=""
            loading="lazy"
            className="h-full w-full object-cover transition-transform duration-slow ease-out group-hover:scale-[1.03]"
          />
        ) : (
          <div className="flex h-full items-center justify-center text-muted-foreground">
            <PlayIcon className="h-8 w-8" aria-hidden="true" />
          </div>
        )}
        {course.category && (
          <span className="absolute left-3 top-3 rounded-md bg-card/95 px-2.5 py-1 text-xs font-medium text-accent shadow-soft">
            {course.category}
          </span>
        )}
      </div>

      <div className="flex flex-1 flex-col gap-3 p-4">
        <div className="space-y-1.5">
          {/* 标题是卡片主链接：整卡可点性强，且保持从左到右的 Tab 顺序 */}
          <h3 className="line-clamp-2 text-base font-semibold leading-snug text-card-foreground">
            <Link
              to={`/courses/${course.id}`}
              className="transition-colors duration-fast ease-out hover:text-accent"
            >
              {course.title}
            </Link>
          </h3>
          {course.description && (
            <p className="line-clamp-2 text-sm leading-relaxed text-muted-foreground">
              {course.description}
            </p>
          )}
        </div>

        <dl className="mt-auto flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-muted-foreground">
          <div className="flex min-w-0 items-center gap-1.5">
            <UserIcon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <dt className="sr-only">讲师</dt>
            <dd className="truncate">讲师：{course.teacher || "待定"}</dd>
          </div>
          <div className="flex items-center gap-1.5">
            <ClockIcon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <dt className="sr-only">时长</dt>
            <dd>{durationLabel}</dd>
          </div>
          {course.level && (
            <div className="flex items-center gap-1.5">
              <dt className="sr-only">级别</dt>
              <dd className="rounded bg-muted px-1.5 py-0.5 font-medium text-muted-foreground">
                {course.level}
              </dd>
            </div>
          )}
        </dl>

        <div className="flex gap-2">
          <button
            type="button"
            onClick={handleJoin}
            disabled={isJoining}
            className="inline-flex min-h-[40px] flex-1 items-center justify-center gap-2 rounded-lg bg-accent px-3 text-sm font-semibold text-accent-foreground transition-[background-color,transform] duration-fast ease-out hover:bg-accent-hover active:scale-[0.98] disabled:opacity-60"
          >
            {isJoining ? (
              <>
                <Spinner className="h-4 w-4" />
                <span>加入中</span>
              </>
            ) : (
              "加入学习"
            )}
          </button>
          <Link
            to={`/courses/${course.id}`}
            className="inline-flex min-h-[40px] flex-1 items-center justify-center rounded-lg border border-border px-3 text-sm font-semibold text-foreground transition-[background-color,border-color,color] duration-fast ease-out hover:border-accent hover:text-accent"
          >
            查看介绍
          </Link>
        </div>
      </div>
    </article>
  );
};

export default CourseCard;
