import { Link, useNavigate, useParams } from "react-router-dom";
import { useGetCourseByIdQuery, useJoinCourseMutation } from "../services/courseApi";
import { useAppSelector } from "../store/hooks";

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
    } catch (error) {
      console.error("加入课程失败", error);
    }
  };

  if (isLoading || !course) {
    return <div className="text-sm text-slate-500">课程加载中...</div>;
  }

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-6 rounded-3xl bg-white p-6 shadow-soft sm:flex-row sm:p-8">
        <div className="w-full sm:w-72">
          <img
            src={course.coverUrl}
            alt={course.title}
            className="h-48 w-full rounded-2xl object-cover sm:h-full"
          />
        </div>
        <div className="flex-1 space-y-4">
          <div className="space-y-3">
            <span className="inline-flex items-center rounded-full bg-brand/10 px-3 py-1 text-xs font-medium text-brand">
              {course.category}
            </span>
            <h1 className="text-2xl font-semibold text-slate-900 sm:text-3xl">{course.title}</h1>
            <p className="text-sm leading-relaxed text-slate-600">{course.description}</p>
          </div>
          <div className="flex flex-wrap gap-4 text-xs text-slate-500">
            <span className="inline-flex items-center gap-2 rounded-full bg-slate-100 px-3 py-1">
              <span className="text-slate-700">主讲数字人</span> {course.teacher}
            </span>
            <span className="inline-flex items-center gap-2 rounded-full bg-slate-100 px-3 py-1">
              <span className="text-slate-700">课程级别</span> {course.level}
            </span>
            <span className="inline-flex items-center gap-2 rounded-full bg-slate-100 px-3 py-1">
              <span className="text-slate-700">时长</span> {durationLabel}
            </span>
          </div>
          <div className="flex flex-col gap-3 sm:flex-row">
            <button
              type="button"
              className="inline-flex items-center justify-center rounded-full bg-brand px-6 py-3 text-sm font-semibold text-white shadow transition hover:-translate-y-0.5 hover:bg-brand-dark hover:shadow-lg disabled:translate-y-0 disabled:bg-brand/60 disabled:shadow-none"
              onClick={handleJoin}
              disabled={joining}
            >
              {joining ? "加入中..." : "加入学习"}
            </button>
            <Link
              to={`/player/${course.id}`}
              className="inline-flex items-center justify-center rounded-full border border-brand px-6 py-3 text-sm font-semibold text-brand transition hover:bg-brand/10"
            >
              立即观看
            </Link>
          </div>
        </div>
      </section>
      <section className="rounded-3xl bg-slate-900/5 p-3 shadow-soft sm:p-5">
        <div className="aspect-video w-full overflow-hidden rounded-2xl bg-black">
          {videoUrl ? (
            <video className="h-full w-full" controls poster={course.coverUrl} src={videoUrl} />
          ) : (
            <div className="flex h-full items-center justify-center text-xs text-slate-400">
              暂无课程视频，请稍后再试
            </div>
          )}
        </div>
        <p className="mt-3 text-xs text-slate-500">
          浏览课程预览后，点击「加入学习」即可记录观看进度并在学习中心继续。
        </p>
      </section>
    </div>
  );
};

export default CourseDetailPage;

