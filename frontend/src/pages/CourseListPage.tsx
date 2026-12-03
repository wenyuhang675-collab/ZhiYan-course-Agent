import { useMemo, useState } from "react";
import CourseGrid from "../shared/CourseGrid";
import { useGetCoursesQuery } from "../services/courseApi";
import { FilterIcon, SearchIcon, SortIcon } from "../shared/icons";
import { btnGhost, inputClass } from "../shared/ui";

type SortKey = "latest" | "name";

const SORT_OPTIONS: { key: SortKey; label: string }[] = [
  // 后端已按 sort_order ↑ / created_at ↓ 返回，「最新」即保持接口顺序
  { key: "latest", label: "最新" },
  { key: "name", label: "名称" }
];

const CourseListPage = () => {
  const { data: courses, isLoading } = useGetCoursesQuery();
  const [keyword, setKeyword] = useState("");
  const [category, setCategory] = useState<string>("all");
  const [sort, setSort] = useState<SortKey>("latest");

  /** 分类来自真实数据，不硬编码，避免出现没有课程的空分类 */
  const categories = useMemo(() => {
    const set = new Set<string>();
    courses?.forEach((course) => {
      if (course.category) set.add(course.category);
    });
    return Array.from(set);
  }, [courses]);

  const filteredCourses = useMemo(() => {
    const q = keyword.trim().toLowerCase();
    const list =
      courses?.filter((course) => {
        const matchCategory = category === "all" || course.category === category;
        if (!matchCategory) return false;
        if (!q) return true;
        return (
          course.title.toLowerCase().includes(q) ||
          course.category.toLowerCase().includes(q) ||
          course.description.toLowerCase().includes(q) ||
          course.teacher.toLowerCase().includes(q)
        );
      }) ?? [];

    if (sort === "name") {
      // 中文按拼音排序，避免 A-Z 排序把中文压到后面
      return [...list].sort((a, b) => a.title.localeCompare(b.title, "zh-CN"));
    }
    return list;
  }, [courses, category, keyword, sort]);

  const hasFilter = keyword.trim() !== "" || category !== "all";
  const resetFilters = () => {
    setKeyword("");
    setCategory("all");
    setSort("latest");
  };

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <p className="text-xs font-semibold uppercase tracking-wide text-accent">课程中心</p>
        <h1 className="text-2xl font-semibold text-foreground sm:text-3xl">
          按知识点组织的研究生课程
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
          每门课都已切分为可检索的知识点，学习时可以直接跳到任意节点，也能随时向 AI 助手提问。
        </p>
      </header>

      {/* 筛选条：搜索 + 分类 + 排序，窄屏纵向堆叠，不产生横向滚动 */}
      <section
        aria-label="课程筛选"
        className="space-y-4 rounded-xl border border-border bg-card p-4 sm:p-5"
      >
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <label htmlFor="course-search" className="sr-only">
              搜索课程
            </label>
            <SearchIcon
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
            <input
              id="course-search"
              type="search"
              value={keyword}
              onChange={(event) => setKeyword(event.target.value)}
              placeholder="搜索课程名称、分类或讲师"
              className={`${inputClass} pl-9`}
            />
          </div>

          <div className="flex items-center gap-2">
            <label
              htmlFor="course-sort"
              className="flex shrink-0 items-center gap-1.5 text-sm text-muted-foreground"
            >
              <SortIcon className="h-4 w-4" aria-hidden="true" />
              排序
            </label>
            <select
              id="course-sort"
              value={sort}
              onChange={(event) => setSort(event.target.value as SortKey)}
              className="min-h-[44px] min-w-0 flex-1 rounded-lg border border-border bg-card px-3 text-sm text-foreground transition-colors duration-fast ease-out hover:border-secondary focus:border-accent focus:outline-none focus:ring-2 focus:ring-ring/30 sm:w-32 sm:flex-none"
            >
              {SORT_OPTIONS.map((option) => (
                <option key={option.key} value={option.key}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <span className="flex shrink-0 items-center gap-1.5 text-sm text-muted-foreground">
            <FilterIcon className="h-4 w-4" aria-hidden="true" />
            分类
          </span>
          {/* 分类可能很多：横向滚动只发生在这一条，不影响页面 */}
          <div
            role="group"
            aria-label="按分类筛选"
            className="-mx-1 flex flex-nowrap gap-2 overflow-x-auto px-1 py-1"
          >
            <CategoryChip
              active={category === "all"}
              onClick={() => setCategory("all")}
              label="全部"
            />
            {categories.map((item) => (
              <CategoryChip
                key={item}
                active={category === item}
                onClick={() => setCategory(item)}
                label={item}
              />
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3 text-sm text-muted-foreground">
          <p aria-live="polite">
            {isLoading
              ? "正在加载课程…"
              : `共 ${filteredCourses.length} 门课程${hasFilter ? "（已筛选）" : ""}`}
          </p>
          {hasFilter && (
            <button type="button" onClick={resetFilters} className={btnGhost}>
              清除筛选
            </button>
          )}
        </div>
      </section>

      <CourseGrid
        courses={filteredCourses}
        isLoading={isLoading}
        emptyVariant={hasFilter ? "no-match" : "no-data"}
        onReset={resetFilters}
      />
    </div>
  );
};

const CategoryChip = ({
  label,
  active,
  onClick
}: {
  label: string;
  active: boolean;
  onClick: () => void;
}) => (
  <button
    type="button"
    onClick={onClick}
    aria-pressed={active}
    className={`shrink-0 rounded-full border px-3.5 py-1.5 text-sm font-medium transition-[background-color,border-color,color] duration-fast ease-out active:scale-[0.98] ${
      active
        ? "border-accent bg-accent text-accent-foreground"
        : "border-border bg-card text-muted-foreground hover:border-accent hover:text-accent"
    }`}
  >
    {label}
  </button>
);

export default CourseListPage;
