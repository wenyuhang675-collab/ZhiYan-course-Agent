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

    // ---------------------------------------------------------------- 队列（2026-12-03）

    /**
     * 已尝试次数（含首次）。用于重试上限判断。
     *
     * <p>为什么单独一个字段而不是从日志推断：需要能直接 SQL 查「失败 3 次的任务」，
     * 而且重试决策要在毫秒级做出，不能靠翻日志。
     */
    @Column(name = "attempt", nullable = false)
    private Integer attempt = 0;

    /**
     * 心跳时间：worker 每次更新进度时刷新。
     *
     * <p>用途：判定「卡死」。如果 RUNNING 但心跳停在 30 分钟前，
     * 说明 worker 进程已经没了（服务重启/崩溃），需要把任务重新排队。
     * 没有这个字段，任务会永久卡在 RUNNING。
     */
    @Column(name = "heartbeat_at")
    private OffsetDateTime heartbeatAt;

    /** 队列位置（仅 QUEUED 时有意义，前端展示「前面还有 N 个」）。 */
    @Column(name = "queue_position")
    private Integer queuePosition;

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
