package com.digitalhuman.model;

import jakarta.persistence.*;
import lombok.Getter;
import lombok.Setter;

import java.time.OffsetDateTime;

/**
 * 大课程（仅分类，不承载业务语义）。
 *
 * <p>决策（2026-12-03）：用户明确「只做分类，不区分语义」，
 * 所以这里只有标题和排序，没有价格、权限、报名等概念。
 *
 * <p>层级：course_group → courses → course_sections → video_nodes（Zhiyan 侧）
 */
@Entity
@Table(name = "course_groups")
@Getter
@Setter
public class CourseGroupEntity {

    @Id
    @Column(columnDefinition = "char(36)")
    private String id;

    @Column(nullable = false, unique = true)
    private String title;

    @Column(columnDefinition = "text")
    private String description;

    @Column(name = "cover_url", columnDefinition = "text")
    private String coverUrl;

    @Column(name = "sort_order", nullable = false)
    private Integer sortOrder = 0;

    @Column(name = "created_at", nullable = false)
    private OffsetDateTime createdAt;

    @Column(name = "updated_at", nullable = false)
    private OffsetDateTime updatedAt;
}
