package com.digitalhuman.dto.admin;

import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.Data;

import java.time.OffsetDateTime;
import java.util.List;

/**
 * 后台课程 DTO（含解析状态、审核状态与小节）。
 *
 * <p>字段名显式声明 snake_case，不依赖全局 Jackson 配置 —— 避免改名时静默失配。
 */
@Data
public class AdminCourseDto {

    private String id;
    private String code;

    @JsonProperty("group_id")
    private String groupId;

    @JsonProperty("group_title")
    private String groupTitle;

    private String title;
    private String description;

    @JsonProperty("cover_url")
    private String coverUrl;

    private String category;
    private String level;
    private String teacher;

    @JsonProperty("sort_order")
    private Integer sortOrder;

    @JsonProperty("created_at")
    private OffsetDateTime createdAt;

    @JsonProperty("updated_at")
    private OffsetDateTime updatedAt;

    // ---------------------------------------------------------------- 审核（2026-12-03）

    /** PENDING | APPROVED | REJECTED | OFFLINE */
    @JsonProperty("review_status")
    private String reviewStatus;

    /** 审核状态中文名，前端直接展示 */
    @JsonProperty("review_status_label")
    private String reviewStatusLabel;

    /** 审核意见（驳回原因等） */
    @JsonProperty("review_note")
    private String reviewNote;

    /** 创建者 id（EDITOR 归属校验用） */
    @JsonProperty("owner_id")
    private String ownerId;

    @JsonProperty("reviewed_at")
    private OffsetDateTime reviewedAt;

    /** 当前课程能否触发解析（只有 APPROVED 才行） */
    @JsonProperty("can_parse")
    private Boolean canParse;

    /** 小节列表 */
    private List<SectionInfo> sections;

    /** 最近一次解析任务的信息（没有则为 null） */
    @JsonProperty("last_parse")
    private ParseInfo lastParse;

    @Data
    public static class SectionInfo {
        private String id;
        private String title;

        @JsonProperty("video_url")
        private String videoUrl;

        private Double duration;

        @JsonProperty("order_index")
        private Integer orderIndex;
    }

    @Data
    public static class ParseInfo {
        @JsonProperty("job_id")
        private String jobId;

        private String status;
        private Double progress;
        private String stage;

        @JsonProperty("node_count")
        private Integer nodeCount;

        private String error;
        private Integer version;

        @JsonProperty("started_at")
        private OffsetDateTime startedAt;

        @JsonProperty("finished_at")
        private OffsetDateTime finishedAt;
    }
}
