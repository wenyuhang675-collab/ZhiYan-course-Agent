package com.digitalhuman.service;

import com.digitalhuman.config.ParseQueueProperties;
import com.digitalhuman.model.ParseJobEntity;
import jakarta.annotation.PreDestroy;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * 解析任务队列调度器（纯调度，不含事务）。
 *
 * <p><b>为什么需要队列</b>（2026-12-03）：
 * 原来直接 {@code @Async} 执行，Spring Boot 默认线程池**无上限** ——
 * 10 个人同时点解析 = 10 个并发云端调用，容易被限流，而且每个任务占一个线程
 * 空转轮询最多 20 分钟。
 *
 * <p><b>模型</b>：生产者-消费者 + 定时扫描
 * <pre>
 * EDITOR 上传 → createJob 建 QUEUED 任务（生产者）
 *                        ↓
 *   本类 @Scheduled 每 5 秒扫描：
 *     ① 回收卡死任务（服务重启留下的 RUNNING）
 *     ② 若 running &lt; maxConcurrent，取队首 QUEUED，提交到固定线程池
 *                        ↓
 *   worker 执行：触发云端解析 → 轮询 → 更新心跳与进度 → READY/FAILED
 * </pre>
 *
 * <p><b>为什么事务操作在 {@link QueueTransactionalOps}</b>：
 * {@code @Transactional} 靠 Spring AOP 代理实现，同类自调用不走代理，
 * 带悲观锁的查询会报「Query requires transaction be in progress」。
 * 必须跨 Bean 调用才生效。
 *
 * <p><b>为什么用 @Scheduled 而不是内存 BlockingQueue</b>：
 * 队列放内存，服务重启就丢；放数据库，重启后能接着跑。
 * 5 秒扫描延迟对「解析 47 秒」这个量级完全可以接受。
 */
@Slf4j
@Service
public class ParseQueueScheduler {

    private final QueueTransactionalOps ops;
    private final ParseExecutor executor;
    private final ParseQueueProperties props;

    /** 固定大小线程池：真正干活的 worker。 */
    private final ExecutorService workers;

    /** 当前在跑的任务数（内存计数，仅用于日志排查）。 */
    private final AtomicInteger inFlight = new AtomicInteger(0);

    public ParseQueueScheduler(QueueTransactionalOps ops,
                               ParseExecutor executor,
                               ParseQueueProperties props) {
        this.ops = ops;
        this.executor = executor;
        this.props = props;
        this.workers = Executors.newFixedThreadPool(
                Math.max(1, props.getMaxConcurrent()),
                r -> {
                    Thread t = new Thread(r);
                    t.setName("parse-worker-" + t.getId());
                    t.setDaemon(true);
                    return t;
                });
        log.info("解析队列已启动：并发上限={} 重试上限={} 扫描间隔={}ms",
                props.getMaxConcurrent(), props.getMaxAttempts(), props.getScanIntervalMs());
    }

    /**
     * 主循环：每 5 秒扫描一次。
     *
     * <p>用 {@code fixedDelay} 而不是 {@code fixedRate}：
     * 上一次扫描如果变慢，fixedRate 会让任务堆积。
     */
    @Scheduled(fixedDelayString = "${parse.queue.scan-interval-ms:5000}")
    public void tick() {
        try {
            // ① 回收卡死任务
            int recovered = ops.recoverStale(
                    props.getStaleTimeoutMinutes(), props.getMaxAttempts());
            if (recovered > 0) {
                log.info("回收卡死任务 {} 个", recovered);
            }

            // ② 还有几个空位
            long dbRunning = ops.countByStatus(ParseJobEntity.STATUS_RUNNING);
            int slots = props.getMaxConcurrent() - (int) dbRunning;
            if (slots <= 0) {
                return;
            }

            // ③ 出队并派发
            for (int i = 0; i < slots; i++) {
                ParseJobEntity job = ops.claimNext();
                if (job == null) {
                    break;
                }
                dispatch(job);
            }
        } catch (Exception exc) {
            // 调度器绝不能抛异常，否则 @Scheduled 后续可能不再触发
            log.error("队列调度异常", exc);
        }
    }

    /** 提交到 worker 线程池执行。 */
    private void dispatch(ParseJobEntity job) {
        String jobId = job.getId();
        inFlight.incrementAndGet();
        workers.submit(() -> {
            try {
                executor.runJob(jobId);
            } catch (Exception exc) {
                log.error("worker 执行异常 job={}", jobId, exc);
            } finally {
                inFlight.decrementAndGet();
            }
        });
    }

    /**
     * 失败重试决策（供 ParseExecutor 调用）。
     *
     * @return true 表示已重新排队；false 表示放弃
     */
    public boolean retryOrGiveUp(String jobId, String error) {
        return ops.retryOrGiveUp(jobId, error, props.getMaxAttempts());
    }

    /** 队列概况（前端展示「前面还有 N 个」）。 */
    public QueueStatus status() {
        long queued = ops.countByStatus(ParseJobEntity.STATUS_QUEUED);
        long runningCount = ops.countByStatus(ParseJobEntity.STATUS_RUNNING);
        return new QueueStatus(
                (int) queued, (int) runningCount,
                props.getMaxConcurrent(), inFlight.get());
    }

    /** 队列状态快照。 */
    public record QueueStatus(int queued, int running, int maxConcurrent, int inFlight) {
    }

    @PreDestroy
    public void shutdown() {
        log.info("关闭解析队列线程池…");
        workers.shutdownNow();
    }
}
