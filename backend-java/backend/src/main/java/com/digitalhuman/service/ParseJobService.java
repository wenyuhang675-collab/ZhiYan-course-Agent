package com.digitalhuman.service;

import com.digitalhuman.exception.BusinessException;
import com.digitalhuman.model.ParseJobEntity;
import com.digitalhuman.repository.ParseJobRepository;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;

/**
 * 解析任务管理：防重复、版本校验、状态流转。
 *
 * <p>这是 2026-12-03 改造的核心。原来反复对同一课程触发解析，
 * {@code replace_nodes} 覆盖写会静默盖掉前一次结果，没有任何提示。
 *
 * <p>现在有三道闸：
 * <ol>
 *   <li><b>运行中拦截</b>：同一课程已有 QUEUED/RUNNING 任务 → 409，并告知任务 id</li>
 *   <li><b>已解析提示</b>：同一视频 hash 已 READY → 409，除非显式 force=true</li>
 *   <li><b>版本校验</b>：重解析提交 expectedVersion，不匹配 → 409（防并发覆盖）</li>
 * </ol>
 */
@Slf4j
@Service
public class ParseJobService {

    private final ParseJobRepository jobRepo;

    public ParseJobService(ParseJobRepository jobRepo) {
        this.jobRepo = jobRepo;
    }

    /**
     * 创建解析任务（带全部防护）。
     *
     * @param courseId        目标课程
     * @param sectionId       小节（可空）
     * @param fileHash        视频文件哈希（可空，为空时跳过「已解析」检查）
     * @param force           true 时允许覆盖已解析过的视频
     * @param expectedVersion 前端持有的当前版本号（可空，为空时跳过版本校验）
     * @param createdBy       操作人
     * @return 新建的任务
     * @throws BusinessException 409 —— 存在冲突
     */
    @Transactional
    public ParseJobEntity createJob(String courseId,
                                    String sectionId,
                                    String fileHash,
                                    boolean force,
                                    Integer expectedVersion,
                                    String createdBy) {

        // ---------- 闸 1：同一课程不能有运行中的任务 ----------
        List<ParseJobEntity> active = jobRepo.findActiveByCourseForUpdate(courseId);
        if (!active.isEmpty()) {
            ParseJobEntity running = active.get(0);
            throw new BusinessException(409,
                    String.format("该课程已有解析任务进行中（id=%s，状态=%s，进度=%.0f%%）。"
                                + "请等待完成、取消该任务，或刷新后再试。",
                            running.getId(), running.getStatus(),
                            (running.getProgress() == null ? 0 : running.getProgress()) * 100));
        }

        // ---------- 闸 2：同一视频已解析过 ----------
        if (fileHash != null && !fileHash.isBlank() && !force) {
            Optional<ParseJobEntity> done =
                    jobRepo.findFirstByFileHashAndStatusOrderByFinishedAtDesc(
                            fileHash, ParseJobEntity.STATUS_READY);
            if (done.isPresent()) {
                ParseJobEntity prev = done.get();
                throw new BusinessException(409,
                        String.format("该视频已于 %s 解析完成（%d 个知识点）。"
                                    + "如果确实要重新解析，请勾选「强制重新解析」。",
                                prev.getFinishedAt(), prev.getNodeCount()));
            }
        }

        // ---------- 闸 3：乐观锁版本校验 ----------
        Optional<ParseJobEntity> latest =
                jobRepo.findFirstByCourseIdOrderByCreatedAtDesc(courseId);
        if (expectedVersion != null && latest.isPresent()) {
            int current = latest.get().getVersion() == null ? 0 : latest.get().getVersion();
            if (current != expectedVersion) {
                throw new BusinessException(409,
                        String.format("课程数据已被修改（当前版本 %d，你提交的是 %d）。"
                                    + "请刷新页面后重试。", current, expectedVersion));
            }
        }

        // ---------- 创建 ----------
        OffsetDateTime now = OffsetDateTime.now(ZoneId.systemDefault());
        ParseJobEntity job = new ParseJobEntity();
        job.setId(UUID.randomUUID().toString());
        job.setCourseId(courseId);
        job.setSectionId(sectionId);
        job.setFileHash(fileHash);
        job.setStatus(ParseJobEntity.STATUS_QUEUED);
        job.setProgress(0.0);
        job.setNodeCount(0);
        job.setVersion(latest.map(j -> (j.getVersion() == null ? 0 : j.getVersion()) + 1).orElse(0));
        job.setCreatedBy(createdBy);
        job.setCreatedAt(now);
        job.setUpdatedAt(now);
        jobRepo.save(job);

        log.info("创建解析任务 id={} course={} version={} force={}",
                job.getId(), courseId, job.getVersion(), force);
        return job;
    }

    /** 标记为运行中。 */
    @Transactional
    public ParseJobEntity markRunning(String jobId, String assetId) {
        ParseJobEntity job = jobRepo.findById(jobId)
                .orElseThrow(() -> new BusinessException(404, "任务不存在: " + jobId));
        job.setStatus(ParseJobEntity.STATUS_RUNNING);
        job.setAssetId(assetId);
        job.setStartedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        job.setUpdatedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        job.setProgress(0.02);
        jobRepo.save(job);
        return job;
    }

    /** 更新进度（由 worker 轮询时调用）。同时刷新心跳。 */
    @Transactional
    public void updateProgress(String jobId, double progress, String stage) {
        jobRepo.findById(jobId).ifPresent(job -> {
            if (!job.isActive()) {
                return;   // 已结束的任务不再更新
            }
            OffsetDateTime now = OffsetDateTime.now(ZoneId.systemDefault());
            job.setProgress(Math.max(0, Math.min(1, progress)));
            job.setStage(stage);
            job.setHeartbeatAt(now);
            job.setUpdatedAt(now);
            jobRepo.save(job);
        });
    }

    /**
     * 只刷新心跳，不改进度。
     *
     * <p>用途：轮询时云端进度没变化（同一 stage、progress 差值小于阈值），
     * 但仍要告诉调度器「worker 还活着」，否则会被判卡死重新排队。
     */
    @Transactional
    public void touchHeartbeat(String jobId) {
        jobRepo.findById(jobId).ifPresent(job -> {
            if (!ParseJobEntity.STATUS_RUNNING.equals(job.getStatus())) {
                return;
            }
            OffsetDateTime now = OffsetDateTime.now(ZoneId.systemDefault());
            job.setHeartbeatAt(now);
            job.setUpdatedAt(now);
            jobRepo.save(job);
        });
    }

    /** 标记完成。 */
    @Transactional
    public void markReady(String jobId, int nodeCount) {
        ParseJobEntity job = jobRepo.findById(jobId)
                .orElseThrow(() -> new BusinessException(404, "任务不存在: " + jobId));
        job.setStatus(ParseJobEntity.STATUS_READY);
        job.setProgress(1.0);
        job.setNodeCount(nodeCount);
        job.setStage("DONE");
        job.setError(null);
        job.setFinishedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        job.setUpdatedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        jobRepo.save(job);
        log.info("解析完成 job={} nodes={}", jobId, nodeCount);
    }

    /** 标记失败。错误信息要清晰，让人一眼看出是 key 问题还是网络问题。 */
    @Transactional
    public void markFailed(String jobId, String error) {
        ParseJobEntity job = jobRepo.findById(jobId)
                .orElseThrow(() -> new BusinessException(404, "任务不存在: " + jobId));
        job.setStatus(ParseJobEntity.STATUS_FAILED);
        String msg = error == null ? "未知错误" : error;
        job.setError(msg.length() > 990 ? msg.substring(0, 990) : msg);
        job.setFinishedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        job.setUpdatedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        jobRepo.save(job);
        log.warn("解析失败 job={} error={}", jobId, msg);
    }

    /** 取消（只能取消 QUEUED/RUNNING）。 */
    @Transactional
    public ParseJobEntity cancel(String jobId) {
        ParseJobEntity job = jobRepo.findById(jobId)
                .orElseThrow(() -> new BusinessException(404, "任务不存在: " + jobId));
        if (!job.isActive()) {
            throw new BusinessException(409,
                    "只能取消排队中或运行中的任务，当前状态：" + job.getStatus());
        }
        job.setStatus(ParseJobEntity.STATUS_CANCELLED);
        job.setFinishedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        job.setUpdatedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        jobRepo.save(job);
        return job;
    }

    /** 某课程最近的解析任务（用于后台展示「上次解析时间」）。 */
    public Optional<ParseJobEntity> latestForCourse(String courseId) {
        return jobRepo.findFirstByCourseIdOrderByCreatedAtDesc(courseId);
    }

    // ---------------------------------------------------------------- 查询

    /** 按 id 查任务。 */
    public ParseJobEntity getJob(String jobId) {
        return jobRepo.findById(jobId)
                .orElseThrow(() -> new BusinessException(404, "任务不存在: " + jobId));
    }

    /** 任务看板分页。 */
    public Page<ParseJobEntity> listJobs(Pageable pageable) {
        return jobRepo.findAllByOrderByCreatedAtDesc(pageable);
    }

    /** 按状态筛选。 */
    public Page<ParseJobEntity> listJobsByStatus(String status, Pageable pageable) {
        String st = status == null ? "" : status.trim().toUpperCase();
        Set<String> allowed = Set.of(
                ParseJobEntity.STATUS_QUEUED, ParseJobEntity.STATUS_RUNNING,
                ParseJobEntity.STATUS_READY, ParseJobEntity.STATUS_FAILED,
                ParseJobEntity.STATUS_CANCELLED);
        if (!allowed.contains(st)) {
            throw new BusinessException(400, "非法的任务状态: " + status);
        }
        return jobRepo.findByStatusOrderByCreatedAtDesc(st, pageable);
    }

    /** 看板统计：各状态任务数。 */
    public Map<String, Object> stats() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("queued", jobRepo.countByStatus(ParseJobEntity.STATUS_QUEUED));
        m.put("running", jobRepo.countByStatus(ParseJobEntity.STATUS_RUNNING));
        m.put("ready", jobRepo.countByStatus(ParseJobEntity.STATUS_READY));
        m.put("failed", jobRepo.countByStatus(ParseJobEntity.STATUS_FAILED));
        m.put("cancelled", jobRepo.countByStatus(ParseJobEntity.STATUS_CANCELLED));
        return m;
    }

    /** 回填资产 id 与文件 hash（上传完成后调用）。 */
    @Transactional
    public void attachAsset(String jobId, String assetId, String fileHash) {
        ParseJobEntity job = jobRepo.findById(jobId)
                .orElseThrow(() -> new BusinessException(404, "任务不存在: " + jobId));
        if (assetId != null) {
            job.setAssetId(assetId);
        }
        if (fileHash != null) {
            job.setFileHash(fileHash);
        }
        job.setUpdatedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        jobRepo.save(job);
    }
}
