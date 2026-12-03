package com.digitalhuman.repository;

import com.digitalhuman.model.CourseGroupEntity;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface CourseGroupRepository extends JpaRepository<CourseGroupEntity, String> {

    List<CourseGroupEntity> findAllByOrderBySortOrderAscCreatedAtAsc();

    Optional<CourseGroupEntity> findByTitle(String title);

    boolean existsByTitle(String title);
}
