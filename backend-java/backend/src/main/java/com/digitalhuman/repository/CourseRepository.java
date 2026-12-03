package com.digitalhuman.repository;

import com.digitalhuman.model.CourseEntity;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.UUID;

public interface CourseRepository extends JpaRepository<CourseEntity, UUID> {

    /**
     * 前台可见的课程：只有审核通过的。
     *
     * <p>为什么单独建方法而不是在 Service 里 filter：
     * 数据库层过滤能走 {@code idx_courses_review} 索引，
     * 而且「哪些课程该给用户看」这个判断只应该有一个实现。
     */
    List<CourseEntity> findByReviewStatusOrderBySortOrderAscCreatedAtDesc(String reviewStatus);

    /** 按审核状态统计（后台首页/审核页用）。 */
    long countByReviewStatus(String reviewStatus);
}
