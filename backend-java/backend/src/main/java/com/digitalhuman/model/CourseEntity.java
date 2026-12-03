package com.digitalhuman.model;

import jakarta.persistence.*;
import lombok.Getter;
import lombok.Setter;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;

@Entity
@Table(name = "courses")
@Getter
@Setter
public class CourseEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    @Column(columnDefinition = "char(36)")
    private UUID id;

    /** 所属大课程（可空）。2026-12-03 新增，用于分类。 */
    @Column(name = "group_id", columnDefinition = "char(36)")
    private String groupId;

    @Column(nullable = false)
    private String title;

    /**
     * 业务唯一标识（URL 友好）。
     * 注意：知识库 key 仍然用 {@link #id}，不用 code —— 避免已有索引重建。
     */
    @Column(length = 64, unique = true)
    private String code;

    @Column(length = 1024)
    private String description;

    @Column(nullable = false)
    private String coverUrl;

    @Column(nullable = false)
    private String category;

    @Column(nullable = false)
    private String level;

    @Column(nullable = false)
    private String teacher;

    @Column(name = "sort_order", nullable = false)
    private Integer sortOrder = 0;

    @Column(nullable = false)
    private OffsetDateTime createdAt;

    @Column(nullable = false)
    private OffsetDateTime updatedAt;

    @OneToMany(mappedBy = "course", cascade = CascadeType.ALL, orphanRemoval = true, fetch = FetchType.LAZY)
    @OrderBy("orderIndex ASC")
    private List<CourseSectionEntity> sections;

    @OneToMany(mappedBy = "course", cascade = CascadeType.ALL, orphanRemoval = true, fetch = FetchType.LAZY)
    @OrderBy("timestampSeconds ASC")
    private List<DigitalScriptEntity> digitalScripts;
}
