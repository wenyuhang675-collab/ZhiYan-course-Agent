package com.digitalhuman.repository;

import com.digitalhuman.model.LearningRecordEntity;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Optional;
import java.util.UUID;

public interface LearningRecordRepository extends JpaRepository<LearningRecordEntity, UUID> {
    Optional<LearningRecordEntity> findByUser_IdAndSection_Id(UUID userId, UUID sectionId);

    java.util.List<LearningRecordEntity> findByUser_IdAndSection_Course_Id(UUID userId, UUID courseId);
}

