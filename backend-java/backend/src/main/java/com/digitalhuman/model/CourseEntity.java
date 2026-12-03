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

    /** 待审核：后台用户刚上传，运营还没看 */
    public static final String REVIEW_PENDING = "PENDING";
    /** 审核通过：可触发解析，前台可见 */
    public static final String REVIEW_APPROVED = "APPROVED";
    /** 驳回：内容不合规，需重新上传 */
    public static final String REVIEW_REJECTED = "REJECTED";
    /** 下架：通过后又被撤下，前台不可见但数据保留 */
    public static final String REVIEW_OFFLINE = "OFFLINE";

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

    // ---------------------------------------------------------------- 审核（2026-12-03）

    /** PENDING | APPROVED | REJECTED | OFFLINE */
    @Column(name = "review_status", nullable = false, length = 16)
    private String reviewStatus = REVIEW_PENDING;

    /** 审核意见（驳回时必填） */
    @Column(name = "review_note", length = 1000)
    private String reviewNote;

    /** 审核人 id */
    @Column(name = "reviewed_by", columnDefinition = "char(36)")
    private String reviewedBy;

    @Column(name = "reviewed_at")
    private OffsetDateTime reviewedAt;

    /** 创建者 id（EDITOR）。用于「只能删自己上传的」归属校验。 */
    @Column(name = "owner_id", columnDefinition = "char(36)")
    private String ownerId;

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

    // ---------------------------------------------------------------- 便捷判断

    /** 是否可触发解析（只有审核通过的才能解析，控制成本）。 */
    public boolean canParse() {
        return REVIEW_APPROVED.equals(reviewStatus);
    }

    /** 前台是否可见。 */
    public boolean isVisibleToUsers() {
        return REVIEW_APPROVED.equals(reviewStatus);
    }
}
