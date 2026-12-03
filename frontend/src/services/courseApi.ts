import { apiSlice } from "./apiSlice";

export interface SectionDto {
  id: string;
  title: string;
  videoUrl: string;
  duration: number;
  orderIndex: number;
}

export interface CourseDto {
  id: string;
  title: string;
  coverUrl: string;
  category: string;
  level: string;
  description: string;
  teacher: string;
  videoUrl?: string;
  duration?: number;
  sections?: SectionDto[];
}

export interface LearningSummary {
  courseId: string;
  progress: number;
}

const mapSectionDto = (section: any): SectionDto => ({
  id: section.id ?? section.section_id ?? "",
  title: section.title ?? "",
  videoUrl: section.video_url ?? section.videoUrl ?? "",
  duration: section.duration ?? 0,
  orderIndex: section.order_index ?? section.orderIndex ?? 0
});

const mapCourseDto = (course: any): CourseDto => ({
  id: course.id ?? course.course_id ?? "",
  title: course.title ?? "",
  coverUrl: course.cover_url ?? course.coverUrl ?? "",
  category: course.category ?? "",
  level: course.level ?? "",
  description: course.description ?? "",
  teacher: course.teacher ?? "",
  videoUrl: course.video_url ?? course.videoUrl,
  duration: course.duration ?? course.video_duration,
  sections: Array.isArray(course.sections)
    ? course.sections.map(mapSectionDto)
    : undefined
});

const mapLearningSummary = (item: any): LearningSummary => ({
  courseId: item.course_id ?? item.courseId ?? "",
  progress: item.progress ?? 0
});

export const courseApi = apiSlice.injectEndpoints({
  endpoints: (builder) => ({
    getCourses: builder.query<CourseDto[], void>({
      query: () => "/courses",
      transformResponse: (response: any[]) => response.map(mapCourseDto),
      providesTags: ["Course"]
    }),
    getCourseById: builder.query<CourseDto, string>({
      query: (courseId) => `/courses/${courseId}`,
      transformResponse: (response: any) => mapCourseDto(response),
      providesTags: (result, error, arg) => [{ type: "Course", id: arg }]
    }),
    getLearningCourses: builder.query<LearningSummary[], void>({
      query: () => "/learning",
      transformResponse: (response: any[]) => response.map(mapLearningSummary),
      providesTags: ["Learning"]
    }),
    joinCourse: builder.mutation<void, { courseId: string }>({
      query: ({ courseId }) => ({
        url: "/learning",
        method: "POST",
        body: { course_id: courseId }
      }),
      invalidatesTags: ["Learning", "Course"]
    }),
    updateProgress: builder.mutation<
      void,
      { courseId: string; progress: number; sectionId?: string }
    >({
      query: ({ courseId, progress, sectionId }) => ({
        url: `/learning/${courseId}/progress`,
        method: "POST",
        body: sectionId ? { section_id: sectionId, progress } : { progress }
      }),
      invalidatesTags: (result, error, { courseId }) => [
        "Learning",
        { type: "Course", id: courseId }
      ]
    })
  })
});

export const {
  useGetCoursesQuery,
  useGetCourseByIdQuery,
  useGetLearningCoursesQuery,
  useJoinCourseMutation,
  useUpdateProgressMutation
} = courseApi;

