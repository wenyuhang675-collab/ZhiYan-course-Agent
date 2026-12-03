import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useGetCourseByIdQuery, useUpdateProgressMutation } from "../services/courseApi";
import { useAppDispatch } from "../store/hooks";
import { setCurrentCourse, setProgress } from "../features/player/playerSlice";
import CourseAIAssistant from "../components/CourseAIAssistant";
import NodeTimeline from "../components/NodeTimeline";
import { aiApi, type VideoNodeBrief } from "../services/aiApi";
import { ChevronRightIcon, ClockIcon, UserIcon } from "../shared/icons";
import { Skeleton } from "../shared/ui";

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

  // 节点数据在页面层拉一次，同时给时间轴和 AI 助手用，避免重复请求
  const [nodes, setNodes] = useState<VideoNodeBrief[]>([]);
  const [nodesLoading, setNodesLoading] = useState(true);
  const [nodesError, setNodesError] = useState("");

  const videoUrl = course?.videoUrl ?? course?.sections?.[0]?.videoUrl ?? "";
  const courseDuration = course?.duration ?? course?.sections?.[0]?.duration ?? 0;

  useEffect(() => {
    if (!courseId) return;
    let alive = true;
    setNodesLoading(true);
    void (async () => {
      try {
        const data = await aiApi.getNodes(courseId);
        if (!alive) return;
        setNodes(data.nodes ?? []);
        setNodesError("");
      } catch (err) {
        if (!alive) return;
        setNodesError((err as Error).message || "知识点加载失败");
      } finally {
        if (alive) setNodesLoading(false);
      }
    })();
    return () => {
      alive = false;
    };
  }, [courseId]);

  const handleLoadedMetadata = () => {
    if (videoRef.current) {
      const realDuration = videoRef.current.duration;
      if (Number.isFinite(realDuration)) setActualDuration(realDuration);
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

  /** 点击时间轴节点 / 笔记时间戳时跳转 */
  const seekTo = useCallback((seconds: number) => {
    const video = videoRef.current;
    if (!video) return;
    video.currentTime = Math.max(0, seconds);
    void video.play().catch(() => undefined);
    // 移动端时间轴在视频下方，跳转后把视频滚回视野，省一次手动滑动
    if (window.matchMedia("(max-width: 1023px)").matches) {
      video.scrollIntoView({ block: "center", behavior: "smooth" });
    }
  }, []);

  useEffect(() => {
    if (courseId) {
      dispatch(setCurrentCourse({ courseId }));
    }
  }, [dispatch, courseId]);

  if (isLoading) {
    return (
      <div className="space-y-5" aria-busy="true">
        <span className="sr-only">课程加载中</span>
        <Skeleton className="h-20 w-full" />
        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_360px]">
          <div className="space-y-4">
            <Skeleton className="aspect-video w-full" />
            <Skeleton className="h-36 w-full" />
          </div>
          <Skeleton className="h-[560px] w-full" />
        </div>
      </div>
    );
  }

  if (!course) {
    return (
      <div className="rounded-xl border border-border bg-card px-6 py-16 text-center">
        <p className="text-base font-semibold text-foreground">没有找到这门课程</p>
        <p className="mt-1.5 text-sm text-muted-foreground">
          课程可能已下架，或者链接不正确。
        </p>
        <Link
          to="/courses"
          className="mt-5 inline-flex min-h-[44px] items-center gap-1.5 rounded-lg bg-accent px-5 text-sm font-semibold text-accent-foreground transition-colors duration-fast ease-out hover:bg-accent-hover"
        >
          返回课程中心
          <ChevronRightIcon className="h-4 w-4" aria-hidden="true" />
        </Link>
      </div>
    );
  }

  const durationMinutes = Math.round(courseDuration || 0);

  return (
    <div className="space-y-5">
      {/* 页头：只保留必要信息，视频区域尽量靠上 */}
      <header className="rounded-xl border border-border bg-card px-5 py-4 sm:px-6">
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
        <h1 className="mt-2 line-clamp-2 text-lg font-semibold text-foreground sm:text-xl">
          {course.title}
        </h1>
        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1.5">
            <UserIcon className="h-3.5 w-3.5" aria-hidden="true" />
            {course.teacher || "讲师待定"}
          </span>
          {durationMinutes > 0 && (
            <span className="inline-flex items-center gap-1.5">
              <ClockIcon className="h-3.5 w-3.5" aria-hidden="true" />
              {durationMinutes} 分钟
            </span>
          )}
          {videoProgress > 0 && (
            <span className="inline-flex items-center gap-1.5 font-medium text-accent">
              已学 {Math.round(videoProgress * 100)}%
            </span>
          )}
        </div>
      </header>

      {!videoUrl ? (
        <div className="rounded-xl border border-border bg-card px-6 py-16 text-center">
          <p className="text-base font-semibold text-foreground">暂未找到课程视频</p>
          <p className="mt-1.5 text-sm text-muted-foreground">
            视频还在转码或上传中，请稍后再试。
          </p>
        </div>
      ) : (
        /**
         * 三栏布局：
         * - <1024px：上下堆叠（视频 → 时间轴 → AI 助手），不使用 fixed 定位
         * - lg：视频 + 时间轴在左，助手在右
         * - xl：时间轴 | 视频 | 助手 完整三栏
         */
        <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(0,1fr)_360px] xl:grid-cols-[minmax(0,260px)_minmax(0,1fr)_360px]">
          {/* 视频 */}
          <div className="order-1 overflow-hidden rounded-xl border border-border bg-card p-2 sm:p-3 lg:col-start-1 lg:row-start-1 xl:col-start-2">
            <video
              ref={videoRef}
              className="aspect-video w-full rounded-lg bg-black"
              controls
              preload="metadata"
              src={videoUrl}
              onTimeUpdate={handleTimeUpdate}
              onSeeked={handleTimeUpdate}
              onLoadedMetadata={handleLoadedMetadata}
            >
              你的浏览器不支持视频播放。
            </video>

            {/* 进度条（视频控件已有，这里作为页内可读的进度反馈） */}
            <div className="px-1 pb-1 pt-3">
              <div className="mb-1.5 flex items-center justify-between text-xs text-muted-foreground">
                <span>学习进度</span>
                <span className="font-medium text-foreground">{Math.round(videoProgress * 100)}%</span>
              </div>
              <div
                className="h-1.5 w-full overflow-hidden rounded-full bg-muted"
                role="progressbar"
                aria-label="课程学习进度"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={Math.round(videoProgress * 100)}
              >
                <div
                  className="h-full rounded-full bg-accent transition-[width] duration-base ease-out"
                  style={{ width: `${Math.round(videoProgress * 100)}%` }}
                />
              </div>
            </div>
          </div>

          {/* 节点时间轴 */}
          <div className="order-2 h-[320px] lg:col-start-1 lg:row-start-2 lg:h-[300px] xl:col-start-1 xl:row-start-1 xl:h-[calc(100vh-10rem)] xl:sticky xl:top-6">
            <NodeTimeline
              nodes={nodes}
              seconds={currentSeconds}
              onSeek={seekTo}
              isLoading={nodesLoading}
              error={nodesError}
            />
          </div>

          {/* AI 助手 */}
          <div className="order-3 h-[560px] lg:sticky lg:top-6 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:h-[calc(100vh-8rem)] xl:col-start-3 xl:row-start-1">
            <CourseAIAssistant
              courseId={courseId}
              seconds={currentSeconds}
              onSeek={seekTo}
              courseTitle={course.title}
              nodes={nodes}
            />
          </div>
        </div>
      )}

      {/* 课程简介：次要信息放最后，不占首屏 */}
      {course.description && (
        <section
          aria-labelledby="player-about-heading"
          className="rounded-xl border border-border bg-card p-5 sm:p-6"
        >
          <h2 id="player-about-heading" className="text-sm font-semibold text-foreground">
            关于这门课
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
            {course.description}
          </p>
        </section>
      )}
    </div>
  );
};

export default PlayerPage;
