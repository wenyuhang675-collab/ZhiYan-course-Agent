import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { useGetCourseByIdQuery, useUpdateProgressMutation } from "../services/courseApi";
import { useAppDispatch } from "../store/hooks";
import { setCurrentCourse, setProgress } from "../features/player/playerSlice";
import CourseAIAssistant from "../components/CourseAIAssistant";

const PlayerPage = () => {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const lastReportedRef = useRef(0);
  const [videoProgress, setVideoProgress] = useState(0);
  // 当前播放秒数：传给 AI 助手做「进度对齐」——助手靠它知道学生看到哪个知识点
  const [currentSeconds, setCurrentSeconds] = useState(0);
  const [actualDuration, setActualDuration] = useState(0);
  const { courseId = "" } = useParams();
  const { data: course, isLoading } = useGetCourseByIdQuery(courseId, { skip: !courseId });
  const [updateProgress] = useUpdateProgressMutation();
  const dispatch = useAppDispatch();

  const videoUrl = course?.videoUrl ?? course?.sections?.[0]?.videoUrl ?? "";
  const courseDuration = course?.duration ?? course?.sections?.[0]?.duration ?? 0;

  const handleLoadedMetadata = () => {
    if (videoRef.current) {
      const realDuration = videoRef.current.duration;
      setActualDuration(realDuration);
    }
  };

  const handleTimeUpdate = () => {
    if (!videoRef.current || !course) return;
    const currentTime = videoRef.current.currentTime;
    const durationToUse = actualDuration > 0 ? actualDuration : courseDuration;

    if (durationToUse <= 0) return;

    // AI 助手需要精确秒数，不受进度上报节流影响
    setCurrentSeconds(currentTime);

    const rawProgress = currentTime / durationToUse;
    const progress = Math.min(1, Math.max(0, rawProgress));

    setVideoProgress(progress);

    if (Math.abs(progress - lastReportedRef.current) >= 0.02) {
      lastReportedRef.current = progress;
      dispatch(setProgress(progress));
      updateProgress({ courseId, progress, sectionId: course.sections?.[0]?.id }).catch(
        () => undefined
      );
    }
  };

  /** 点击笔记/引用里的时间戳时跳转 */
  const seekTo = (seconds: number) => {
    const video = videoRef.current;
    if (!video) return;
    video.currentTime = Math.max(0, seconds);
    void video.play().catch(() => undefined);
  };

  useEffect(() => {
    if (courseId) {
      dispatch(setCurrentCourse({ courseId }));
    }
  }, [dispatch, courseId]);

  if (isLoading || !course) {
    return <div className="text-sm text-slate-500">视频加载中...</div>;
  }

  if (!videoUrl) {
    return <div className="text-sm text-slate-500">暂未找到课程视频，请稍后再试。</div>;
  }

  return (
    <div className="space-y-6">
      <header className="mx-auto w-full max-w-7xl rounded-3xl bg-white/80 px-5 py-4 shadow-soft backdrop-blur-sm sm:px-6">
        <p className="text-xs uppercase tracking-wide text-brand">正在学习</p>
        <h1 className="mt-1 text-xl font-semibold text-slate-900 sm:text-2xl line-clamp-2">
          {course.title}
        </h1>
        <p className="mt-2 text-xs leading-relaxed text-slate-600 sm:text-sm line-clamp-3">
          {course.description || "有问题可以随时向 AI 助手提问。"}
        </p>
      </header>

      <div className="mx-auto grid w-full max-w-7xl gap-6 lg:grid-cols-[1fr,400px]">
        <div className="space-y-4">
          <div className="rounded-3xl bg-slate-900/5 p-3 shadow-soft sm:p-5">
            <video
              ref={videoRef}
              className="aspect-video w-full rounded-2xl bg-black object-cover"
              controls
              src={videoUrl}
              onTimeUpdate={handleTimeUpdate}
              onSeeked={handleTimeUpdate}
              onLoadedMetadata={handleLoadedMetadata}
            />
          </div>

          <div className="rounded-3xl bg-white p-5 shadow-soft sm:p-6">
            <h3 className="mb-3 text-sm font-semibold text-slate-800">课程信息</h3>
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <p className="text-xs text-slate-500">授课教师</p>
                <p className="font-medium text-slate-700">{course.teacher || "未知"}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">课程时长</p>
                <p className="font-medium text-slate-700">{Math.round(courseDuration || 0)} 分钟</p>
              </div>
            </div>
            {videoProgress > 0 && (
              <div className="mt-4">
                <div className="mb-1 flex items-center justify-between text-xs text-slate-500">
                  <span>学习进度</span>
                  <span>{Math.round(videoProgress * 100)}%</span>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-blue-500 transition-all"
                    style={{ width: `${Math.round(videoProgress * 100)}%` }}
                  />
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="hidden lg:block">
          <div className="sticky top-6 h-[calc(100vh-8rem)]">
            <CourseAIAssistant
              courseId={courseId}
              seconds={currentSeconds}
              onSeek={seekTo}
              courseTitle={course.title}
            />
          </div>
        </div>
      </div>
    </div>
  );
};

export default PlayerPage;
