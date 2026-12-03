package com.digitalhuman.service;

import com.digitalhuman.dto.JoinCourseRequest;
import com.digitalhuman.dto.LearningSummaryDto;
import com.digitalhuman.dto.ProgressUpdateRequest;
import com.digitalhuman.model.*;
import com.digitalhuman.repository.CourseRepository;
import com.digitalhuman.repository.CourseSectionRepository;
import com.digitalhuman.repository.LearningRecordRepository;
import com.digitalhuman.repository.UserCourseRepository;
import org.springframework.stereotype.Service;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;
import java.util.stream.Collectors;

@Service
public class LearningService {

    private final UserCourseRepository userCourseRepository;
    private final CourseRepository courseRepository;
    private final CourseSectionRepository sectionRepository;
    private final LearningRecordRepository learningRecordRepository;

    public LearningService(UserCourseRepository userCourseRepository,
                           CourseRepository courseRepository,
                           CourseSectionRepository sectionRepository,
                           LearningRecordRepository learningRecordRepository) {
        this.userCourseRepository = userCourseRepository;
        this.courseRepository = courseRepository;
        this.sectionRepository = sectionRepository;
        this.learningRecordRepository = learningRecordRepository;
    }

    public void joinCourse(UserEntity user, JoinCourseRequest request) {
        CourseEntity course = courseRepository.findById(request.getCourseId())
                .orElseThrow(() -> new IllegalArgumentException("课程不存在"));
        userCourseRepository.findByUser_IdAndCourse_Id(user.getId(), course.getId())
                .orElseGet(() -> {
                    UserCourseEntity uc = new UserCourseEntity();
                    uc.setUser(user);
                    uc.setCourse(course);
                    uc.setStatus("IN_PROGRESS");
                    uc.setJoinedAt(OffsetDateTime.now());
                    return userCourseRepository.save(uc);
                });
    }

    public List<LearningSummaryDto> getLearningCourses(UserEntity user) {
        return userCourseRepository.findByUser(user)
                .stream()
                .map(userCourse -> {
                    UUID courseId = userCourse.getCourse().getId();
                    List<CourseSectionEntity> sections = sectionRepository.findByCourse_IdOrderByOrderIndexAsc(courseId);
                    List<LearningRecordEntity> records = learningRecordRepository
                            .findByUser_IdAndSection_Course_Id(user.getId(), courseId);
                    double progress = sections.isEmpty() ? 0.0 :
                            records.stream().mapToDouble(LearningRecordEntity::getProgress).average().orElse(0.0);
                    UUID lastSectionId = records.stream()
                            .sorted((a, b) -> b.getUpdatedAt().compareTo(a.getUpdatedAt()))
                            .map(record -> record.getSection().getId())
                            .findFirst()
                            .orElseGet(() -> sections.isEmpty() ? null : sections.get(0).getId());
                    return LearningSummaryDto.builder()
                            .courseId(courseId)
                            .progress(progress)
                            .lastSectionId(lastSectionId)
                            .build();
                })
                .collect(Collectors.toList());
    }

    public void updateProgress(UserEntity user, UUID courseId, ProgressUpdateRequest request) {
        CourseSectionEntity section = sectionRepository.findById(request.getSectionId())
                .orElseThrow(() -> new IllegalArgumentException("章节不存在"));
        userCourseRepository.findByUser_IdAndCourse_Id(user.getId(), courseId)
                .orElseThrow(() -> new IllegalStateException("用户未加入该课程"));
        if (!section.getCourse().getId().equals(courseId)) {
            throw new IllegalArgumentException("章节不属于当前课程");
        }
        LearningRecordEntity record = learningRecordRepository.findByUser_IdAndSection_Id(user.getId(), section.getId())
                .orElseGet(() -> {
                    LearningRecordEntity newRecord = new LearningRecordEntity();
                    newRecord.setUser(user);
                    newRecord.setSection(section);
                    return newRecord;
                });
        record.setProgress(request.getProgress());
        record.setCompleted(request.getProgress() >= 0.99);
        record.setUpdatedAt(OffsetDateTime.now());
        learningRecordRepository.save(record);
    }
}

