package com.digitalhuman.repository;

import com.digitalhuman.model.CourseSectionEntity;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.UUID;

public interface CourseSectionRepository extends JpaRepository<CourseSectionEntity, UUID> {
    List<CourseSectionEntity> findByCourse_IdOrderByOrderIndexAsc(UUID courseId);
}

