package com.digitalhuman.repository;

import com.digitalhuman.model.UserCourseEntity;
import com.digitalhuman.model.UserEntity;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

public interface UserCourseRepository extends JpaRepository<UserCourseEntity, UUID> {
    Optional<UserCourseEntity> findByUser_IdAndCourse_Id(UUID userId, UUID courseId);

    List<UserCourseEntity> findByUser(UserEntity user);
}

