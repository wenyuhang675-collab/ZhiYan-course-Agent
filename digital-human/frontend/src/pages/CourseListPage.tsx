import { useState } from "react";
import CourseGrid from "../shared/CourseGrid";
import { useGetCoursesQuery } from "../services/courseApi";

const CourseListPage = () => {
  const { data: courses, isLoading } = useGetCoursesQuery();
  const [keyword, setKeyword] = useState("");

  const filteredCourses =
    courses?.filter(
      (course) =>
        course.title.includes(keyword) ||
        course.category.includes(keyword) ||
        course.description.includes(keyword)
    ) ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <span className="text-xs uppercase tracking-wide text-brand">课程列表</span>
          <h1 className="text-2xl font-semibold text-slate-800">课程中心</h1>
        </div>
        <input
          type="search"
          value={keyword}
          onChange={(event) => setKeyword(event.target.value)}
          placeholder="搜索课程或分类"
          className="w-full rounded-full border border-slate-200 px-4 py-2 text-sm shadow-sm focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30 sm:w-72"
        />
      </div>
      <CourseGrid courses={filteredCourses} isLoading={isLoading} />
    </div>
  );
};

export default CourseListPage;

