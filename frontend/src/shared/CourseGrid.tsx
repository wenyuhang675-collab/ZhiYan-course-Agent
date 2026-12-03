import { Link } from "react-router-dom";
import CourseCard from "./CourseCard";
import { CourseDto } from "../services/courseApi";
import { BookIcon, SearchIcon } from "./icons";
import { CourseCardSkeleton, EmptyState, btnPrimary } from "./ui";

interface Props {
  courses: CourseDto[];
  isLoading?: boolean;
  /** 空状态的变体：无数据 vs 筛选/搜索无结果，引导文案不同 */
  emptyVariant?: "no-data" | "no-match";
  /** 重置筛选（no-match 时提供） */
  onReset?: () => void;
  /** 骨架卡片数量 */
  skeletonCount?: number;
}

const CourseGrid = ({
  courses,
  isLoading = false,
  emptyVariant = "no-data",
  onReset,
  skeletonCount = 6
}: Props) => {
  // 加载态：渲染等量骨架卡片，保留布局高度（规范 §8.2）
  if (isLoading) {
    return (
      <div
        className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3"
        aria-busy="true"
        aria-live="polite"
      >
        <span className="sr-only">课程加载中</span>
        {Array.from({ length: skeletonCount }).map((_, index) => (
          <CourseCardSkeleton key={index} />
        ))}
      </div>
    );
  }

  if (!courses.length) {
    if (emptyVariant === "no-match") {
      return (
        <EmptyState
          icon={<SearchIcon className="h-6 w-6" />}
          title="没有找到匹配的课程"
          description="换个关键词，或清除筛选条件看看全部课程。"
          action={
            onReset ? (
              <button type="button" onClick={onReset} className={btnPrimary}>
                清除筛选条件
              </button>
            ) : undefined
          }
        />
      );
    }

    return (
      <EmptyState
        icon={<BookIcon className="h-6 w-6" />}
        title="还没有可学习的课程"
        description="课程内容正在准备中。你可以先去 AI 助手了解平台已有的知识点。"
        action={
          <Link to="/assistant" className={btnPrimary}>
            去问 AI 助手
          </Link>
        }
      />
    );
  }

  return (
    <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
      {courses.map((course) => (
        <CourseCard key={course.id} course={course} />
      ))}
    </div>
  );
};

export default CourseGrid;
