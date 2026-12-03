package com.digitalhuman.model;

import jakarta.persistence.*;
import lombok.Getter;
import lombok.Setter;

import java.time.OffsetDateTime;

/**
 * 解析任务。
 *
 * <p>解决的问题（2026-12-03）：之前反复对同一课程触发解析，
 * {@code replace_nodes} 是覆盖写，后一次会静默盖掉前一次结果。
 *
 * <p>三层防护：
 * <ol>
 *   <li>数据层：{@code course_sections.video_url} 唯一 —— 一个视频不能绑两个课程</li>
 *   <li>任务层：同一课程同时只能有一个 RUNNING 任务（应用层行锁）</li>
 *   <li>应用层：重解析必须带 expectedVersion，不匹配就 409</li>
 * </ol>
 */
@Entity
@Table(name = "parse_jobs")
@Getter
@Setter
public class ParseJobEntity {

    public static final String STATUS_QUEUED = "QUEUED";
    public static final String STATUS_RUNNING = "RUNNING";
    public static final String STATUS_READY = "READY";
    public static final String STATUS_FAILED = "FAILED";
    public static final String STATUS_CANCELLED = "CANCELLED";

    @Id
    @Column(columnDefinition = "char(36)")
    private String id;

    @Column(name = "course_id", nullable = false, columnDefinition = "char(36)")
    private String courseId;

    @Column(name = "section_id", columnDefinition = "char(36)")
    private String sectionId;

    /** Zhiyan 侧的资产 id（上传后返回） */
    @Column(name = "asset_id", length = 32)
    private String assetId;

    /** 视频文件 sha256，用于「同视频已解析过」的提示 */
    @Column(name = "file_hash", length = 64)
    private String fileHash;

    @Column(nullable = false, length = 16)
    private String status = STATUS_QUEUED;

    @Column(nullable = false)
    private Double progress = 0.0;

    @Column(length = 32)
    private String stage;

    @Column(name = "node_count", nullable = false)
    private Integer nodeCount = 0;

    @Column(length = 1000)
    private String error;

    /**
     * 乐观锁版本号。每次状态流转 +1。
     * 前端重解析时提交当前 version，不匹配说明数据已被改动 → 409。
     */
    @Column(nullable = false)
    private Integer version = 0;

    @Column(name = "started_at")
    private OffsetDateTime startedAt;

    @Column(name = "finished_at")
    private OffsetDateTime finishedAt;

    @Column(name = "created_by", columnDefinition = "char(36)")
    private String createdBy;

    @Column(name = "created_at", nullable = false)
    private OffsetDateTime createdAt;

    @Column(name = "updated_at", nullable = false)
    private OffsetDateTime updatedAt;

    /** 是否处于运行中（含排队）。 */
    public boolean isActive() {
        return STATUS_QUEUED.equals(status) || STATUS_RUNNING.equals(status);
    }
}
