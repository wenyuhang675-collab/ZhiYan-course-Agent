package com.digitalhuman.service;

import com.digitalhuman.dto.CourseDto;
import com.digitalhuman.dto.SectionDto;
import com.digitalhuman.model.CourseEntity;
import com.digitalhuman.model.CourseSectionEntity;
import com.digitalhuman.repository.CourseRepository;
import com.digitalhuman.repository.CourseSectionRepository;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.UUID;
import java.util.stream.Collectors;

@Service
public class CourseService {

    private final CourseRepository courseRepository;
    private final CourseSectionRepository sectionRepository;

    public CourseService(CourseRepository courseRepository,
                         CourseSectionRepository sectionRepository) {
        this.courseRepository = courseRepository;
        this.sectionRepository = sectionRepository;
    }

    public List<CourseDto> getAllCourses() {
        return courseRepository.findAll()
                .stream()
                .map(this::toCourseDtoWithoutSections)
                .collect(Collectors.toList());
    }

    public CourseDto getCourseById(UUID courseId) {
        CourseEntity course = courseRepository.findById(courseId)
                .orElseThrow(() -> new IllegalArgumentException("课程不存在"));
        List<CourseSectionEntity> sections = sectionRepository.findByCourse_IdOrderByOrderIndexAsc(courseId);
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
                .sections(java.util.Collections.emptyList())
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

