package com.digitalhuman.service;

import com.digitalhuman.model.ParseJobEntity;
import com.digitalhuman.repository.ParseJobRepository;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.util.List;
import java.util.Optional;

/**
 * 队列的事务操作。
 *
 * <p><b>为什么要单独一个 Bean</b>（2026-12-03 踩的坑）：
 * 一开始把这些 {@code @Transactional} 方法放在 {@link ParseQueueScheduler} 里，
 * 由同类的 {@code @Scheduled} 方法直接调用 —— **Spring AOP 代理不生效**（自调用问题），
 * 带悲观锁的查询会报：
 *
 * <pre>
 * InvalidDataAccessApiUsageException:
 * Query requires transaction be in progress, but no transaction is known to be in progress
 * </pre>
 *
 * <p>Spring 的 {@code @Transactional} 靠动态代理实现，只有**跨 Bean 调用**才会经过代理。
 * {@code this.claimNext()} 这种自调用直接走原对象，注解形同虚设。
 *
 * <p>拆出来后：
 * <pre>
 * ParseQueueScheduler (@Scheduled, 无事务)
 *        ↓ 调用（跨 Bean，走代理）
 * QueueTransactionalOps (@Transactional, 有事务)
 * </pre>
 */
@Slf4j
@Service
public class QueueTransactionalOps {

    private final ParseJobRepository jobRepo;

    public QueueTransactionalOps(ParseJobRepository jobRepo) {
        this.jobRepo = jobRepo;
    }

    /**
     * 取队首任务并标记 RUNNING（原子操作）。
     *
     * <p>在事务内加悲观锁，保证多 worker 不会拿到同一条任务。
     * {@code REQUIRES_NEW}：独立事务，不参与外层事务，
     * 避免调度循环里的异常把已出队的任务回滚。
     */
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public ParseJobEntity claimNext() {
        List<ParseJobEntity> head = jobRepo.findQueueHeadForUpdate(PageRequest.of(0, 1));
        if (head.isEmpty()) {
            return null;
        }
        ParseJobEntity job = head.get(0);

        OffsetDateTime now = OffsetDateTime.now(ZoneId.systemDefault());
        job.setStatus(ParseJobEntity.STATUS_RUNNING);
        job.setAttempt((job.getAttempt() == null ? 0 : job.getAttempt()) + 1);
        job.setStartedAt(now);
        job.setHeartbeatAt(now);
        job.setUpdatedAt(now);
        job.setStage("QUEUED");
        job.setProgress(0.02);
        jobRepo.save(job);

        log.info("出队 job={} course={} 第 {} 次尝试",
                job.getId(), job.getCourseId(), job.getAttempt());
        return job;
    }

    /**
     * 回收卡死任务：RUNNING 但心跳超时。
     *
     * @return 回收的任务数
     */
    @Transactional
    public int recoverStale(int staleTimeoutMinutes, int maxAttempts) {
        // 直接用 SQL 的 DATE_SUB(NOW(), ...) 比较，不传 Java 时间对象 ——
        // 避免 Hibernate 在 OffsetDateTime 上做时区转换导致差 8 小时。
        List<ParseJobEntity> stale = jobRepo.findStaleRunning(staleTimeoutMinutes);
        if (stale.isEmpty()) {
            return 0;
        }

        OffsetDateTime now = OffsetDateTime.now(ZoneId.systemDefault());
        for (ParseJobEntity job : stale) {
            int attempt = job.getAttempt() == null ? 1 : job.getAttempt();
            if (attempt < maxAttempts) {
                job.setStatus(ParseJobEntity.STATUS_QUEUED);
                job.setStage("REQUEUED");
                job.setError("检测到任务卡死（心跳超时），已重新排队（第 "
                        + (attempt + 1) + " 次）");
                log.warn("任务卡死，重新排队 job={} attempt={}", job.getId(), attempt);
            } else {
                job.setStatus(ParseJobEntity.STATUS_FAILED);
                job.setError("任务卡死且重试次数已用完，请手工排查");
                job.setFinishedAt(now);
                log.error("任务卡死且重试耗尽 job={}", job.getId());
            }
            job.setHeartbeatAt(now);
            job.setUpdatedAt(now);
            jobRepo.save(job);
        }
        return stale.size();
    }

    /**
     * 失败重试决策。
     *
     * @return true 表示已重新排队（调用方不要标 FAILED）；
     *         false 表示重试额度用完
     */
    @Transactional
    public boolean retryOrGiveUp(String jobId, String error, int maxAttempts) {
        Optional<ParseJobEntity> opt = jobRepo.findById(jobId);
        if (opt.isEmpty()) {
            return false;
        }
        ParseJobEntity job = opt.get();
        int attempt = job.getAttempt() == null ? 1 : job.getAttempt();

        if (attempt >= maxAttempts) {
            return false;
        }

        OffsetDateTime now = OffsetDateTime.now(ZoneId.systemDefault());
        job.setStatus(ParseJobEntity.STATUS_QUEUED);
        job.setStage("RETRY_WAITING");
        job.setError("第 " + attempt + " 次失败：" + brief(error) + "，等待重试");
        job.setProgress(0.0);
        job.setHeartbeatAt(now);
        job.setUpdatedAt(now);
        jobRepo.save(job);

        log.warn("任务失败将重试 job={} attempt={}/{} 原因={}",
                jobId, attempt, maxAttempts, brief(error));
        return true;
    }

    /** 队列计数（只读，不需要事务但放这里保持职责集中）。 */
    public long countByStatus(String status) {
        return jobRepo.countByStatus(status);
    }

    private static String brief(String s) {
        if (s == null) {
            return "未知";
        }
        return s.length() > 200 ? s.substring(0, 200) + "…" : s;
    }
}
