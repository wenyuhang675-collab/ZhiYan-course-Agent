import { Link, useNavigate } from "react-router-dom";
import { CourseDto, useJoinCourseMutation } from "../services/courseApi";
import { useAppSelector } from "../store/hooks";
import { useState } from "react";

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
    } catch (error) {
      console.error("加入课程失败", error);
    } finally {
      setIsJoining(false);
    }
  };

  return (
    <div className="flex h-full flex-col overflow-hidden rounded-3xl bg-white shadow-soft transition hover:-translate-y-1 hover:shadow-lg">
      <div className="relative h-44 w-full overflow-hidden">
        <img src={course.coverUrl} alt={course.title} className="h-full w-full object-cover" />
        <span className="absolute left-4 top-4 rounded-full bg-white/85 px-3 py-1 text-xs font-medium text-brand">
          {course.category}
        </span>
      </div>
      <div className="flex flex-1 flex-col gap-3 p-4">
        <div className="space-y-2">
          <h3 className="text-base font-semibold text-slate-900 line-clamp-2">{course.title}</h3>
          <p className="line-clamp-3 text-xs text-slate-500">{course.description}</p>
        </div>
        <div className="flex items-center justify-between text-xs text-slate-500">
          <span className="truncate">数字人讲解：{course.teacher}</span>
          <span>级别：{course.level}</span>
        </div>
        <div className="text-xs text-slate-400">{durationLabel}</div>
        <div className="mt-auto flex flex-col gap-2 sm:flex-row">
          <button
            type="button"
            className="inline-flex flex-1 items-center justify-center rounded-full bg-brand px-4 py-2 text-xs font-semibold text-white transition hover:bg-brand-dark disabled:bg-brand/60"
            onClick={handleJoin}
            disabled={isJoining}
          >
            {isJoining ? "加入中..." : "加入学习"}
          </button>
          <Link
            to={`/courses/${course.id}`}
            className="inline-flex flex-1 items-center justify-center rounded-full border border-brand px-4 py-2 text-xs font-semibold text-brand transition hover:bg-brand/10"
          >
            查看介绍
          </Link>
        </div>
      </div>
    </div>
  );
};

export default CourseCard;

