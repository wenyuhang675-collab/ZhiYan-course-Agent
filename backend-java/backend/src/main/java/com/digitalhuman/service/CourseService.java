package com.digitalhuman.service;

import com.digitalhuman.dto.CourseDto;
import com.digitalhuman.dto.SectionDto;
import com.digitalhuman.model.CourseEntity;
import com.digitalhuman.model.CourseSectionEntity;
import com.digitalhuman.repository.CourseRepository;
import com.digitalhuman.repository.CourseSectionRepository;
import org.springframework.stereotype.Service;

import java.util.Collections;
import java.util.List;
import java.util.UUID;
import java.util.stream.Collectors;

/**
 * 前台课程查询。
 *
 * <p><b>2026-12-03 重要改动</b>：前台只返回**审核通过**（APPROVED）的课程。
 *
 * <p>之前 {@code getAllCourses()} 直接 {@code findAll()}，导致：
 * <ul>
 *   <li>待审核的课程会被用户看到</li>
 *   <li>已驳回、已下架的课程依然可见 —— 下架功能等于失效</li>
 * </ul>
 *
 * <p>后台查询走 {@code AdminCourseService}，那里返回全部状态，
 * 两个入口职责分开，不要混用。
 */
@Service
public class CourseService {

    private final CourseRepository courseRepository;
    private final CourseSectionRepository sectionRepository;

    public CourseService(CourseRepository courseRepository,
                         CourseSectionRepository sectionRepository) {
        this.courseRepository = courseRepository;
        this.sectionRepository = sectionRepository;
    }

    /**
     * 前台课程列表：只返回审核通过的。
     *
     * <p>排序：先按 sortOrder，再按创建时间倒序（新的在前）。
     */
    public List<CourseDto> getAllCourses() {
        return courseRepository
                .findByReviewStatusOrderBySortOrderAscCreatedAtDesc(CourseEntity.REVIEW_APPROVED)
                .stream()
                .map(this::toCourseDtoWithoutSections)
                .collect(Collectors.toList());
    }

    /**
     * 前台课程详情。
     *
     * <p>未审核通过的课程对前台不可见，直接 404 ——
     * 不返回 403，避免泄露「这个 id 存在但你看不到」的信息。
     */
    public CourseDto getCourseById(UUID courseId) {
        CourseEntity course = courseRepository.findById(courseId)
                .orElseThrow(() -> new IllegalArgumentException("课程不存在: " + courseId));

        if (!course.isVisibleToUsers()) {
            throw new IllegalArgumentException("课程不存在: " + courseId);
        }

        List<CourseSectionEntity> sections =
                sectionRepository.findByCourse_IdOrderByOrderIndexAsc(courseId);
        return toCourseDto(course, sections);
    }

    private CourseDto toCourseDtoWithoutSections(CourseEntity course) {
        return CourseDto.builder()
                .id(course.getId())
                .title(course.getTitle())
                .description(course.getDescription())
                .coverUrl(course.getCoverUrl())
                .category(course.getCategory())
                .level(course.getLevel())
                .teacher(course.getTeacher())
                .sections(Collections.emptyList())
                .build();
    }

    private CourseDto toCourseDto(CourseEntity course, List<CourseSectionEntity> sections) {
        return CourseDto.builder()
                .id(course.getId())
                .title(course.getTitle())
                .description(course.getDescription())
                .coverUrl(course.getCoverUrl())
                .category(course.getCategory())
                .level(course.getLevel())
                .teacher(course.getTeacher())
                .sections(sections.stream()
                        .map(this::toSectionDto)
                        .collect(Collectors.toList()))
                .build();
    }

    private SectionDto toSectionDto(CourseSectionEntity section) {
        return SectionDto.builder()
                .id(section.getId())
                .title(section.getTitle())
                .videoUrl(section.getVideoUrl())
                .duration(section.getDuration())
                .orderIndex(section.getOrderIndex())
                .build();
    }
}
