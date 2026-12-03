package com.digitalhuman.repository;

import com.digitalhuman.model.DigitalScriptEntity;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.UUID;

public interface DigitalScriptRepository extends JpaRepository<DigitalScriptEntity, UUID> {
    List<DigitalScriptEntity> findByCourse_IdOrderByTimestampSecondsAsc(UUID courseId);
}

