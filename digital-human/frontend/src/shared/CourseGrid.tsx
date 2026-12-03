import CourseCard from "./CourseCard";
import { CourseDto } from "../services/courseApi";

interface Props {
  courses: CourseDto[];
  isLoading?: boolean;
}

const CourseGrid = ({ courses, isLoading = false }: Props) => {
  if (isLoading) {
    return <div className="text-sm text-slate-500">课程加载中，请稍候...</div>;
  }

  if (!courses.length) {
    return <div className="text-sm text-slate-500">暂无课程数据。</div>;
  }

  return (
    <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
      {courses.map((course) => (
        <CourseCard key={course.id} course={course} />
      ))}
    </div>
  );
};

export default CourseGrid;

