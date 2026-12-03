package com.digitalhuman.service;

import com.digitalhuman.config.ParseQueueProperties;
import com.digitalhuman.model.ParseJobEntity;
import com.fasterxml.jackson.databind.JsonNode;
import lombok.extern.slf4j.Slf4j;
import org.springframework.context.annotation.Lazy;
import org.springframework.stereotype.Service;

import java.util.Map;

/**
 * 解析任务执行器：真正调云端解析并轮询状态的 worker。
 *
 * <p>由 {@link ParseQueueScheduler} 出队后调用，**不再自己 @Async** ——
 * 并发控制统一交给队列，避免两套机制打架。
 *
 * <p>流程：
 * <pre>
 * ① 调 POST /api/assets/{assetId}/analyze 触发云端解析
 * ② 每 2 秒轮询 GET /api/assets/{assetId}/status
 * ③ 每次轮询刷新心跳（让调度器知道这个任务还活着）
 * ④ READY → markReady
 *   FAILED → 交给队列决定重试还是放弃
 * </pre>
 *
 * <p><b>失败即停</b>：云端失败不回退本地 OCR/ASR。本地 ASR 在 CPU 上要 319 秒，
 * 回退会把「失败」变成「慢 10 倍的成功」，反而掩盖真实问题。
 */
@Slf4j
@Service
public class ParseExecutor {

    private static final long POLL_INTERVAL_MS = 2000L;

    private final ParseJobService jobService;
    private final ZhiyanService zhiyan;
    private final ParseQueueProperties props;
    private final ParseQueueScheduler scheduler;

    /**
     * {@code @Lazy} 打破循环依赖：
     * ParseQueueScheduler → ParseExecutor → ParseQueueScheduler。
     * 用 @Lazy 让 scheduler 变成延迟代理，启动时不会真的去构造对方。
     */
    public ParseExecutor(ParseJobService jobService,
                         ZhiyanService zhiyan,
                         ParseQueueProperties props,
                         @Lazy ParseQueueScheduler scheduler) {
        this.jobService = jobService;
        this.zhiyan = zhiyan;
        this.props = props;
        this.scheduler = scheduler;
    }

    /**
     * 执行一个已出队的任务。
     *
     * @param jobId 任务 id（此时数据库状态已是 RUNNING，attempt 已 +1）
     */
    public void runJob(String jobId) {
        ParseJobEntity job = jobService.getJob(jobId);
        String assetId = job.getAssetId();

        if (assetId == null || assetId.isBlank()) {
            // 没有资产 id 说明上传没成功，重试也没用，直接失败
            jobService.markFailed(jobId, "任务没有关联资产 id，请重新上传视频");
            return;
        }

        log.info("开始执行 job={} asset={} attempt={}", jobId, assetId, job.getAttempt());

        try {
            // ① 触发云端解析
            try {
                zhiyan.post("/api/assets/" + assetId + "/analyze", Map.of(), null);
            } catch (Exception exc) {
                failOrRetry(jobId, "触发解析失败：" + exc.getMessage());
                return;
            }

            // ② 轮询
            long deadline = System.currentTimeMillis()
                    + props.getJobTimeoutMinutes() * 60_000L;
            String lastStage = null;
            double lastProgress = -1;

            while (System.currentTimeMillis() < deadline) {
                Thread.sleep(POLL_INTERVAL_MS);

                JsonNode st;
                try {
                    st = zhiyan.get("/api/assets/" + assetId + "/status", Map.of(), null);
                } catch (Exception exc) {
                    // 轮询失败不立即判死 —— 云端可能在忙，继续下一次
                    log.warn("轮询失败 job={} : {}", jobId, exc.getMessage());
                    continue;
                }

                String status = st.path("status").asText("");
                double progress = st.path("progress").asDouble(0);
                String stage = st.path("stage").asText("");
                String detail = st.path("stage_detail").asText("");
                int nodeCount = st.path("node_count").asInt(0);

                // 每次轮询都刷新心跳：证明这个 worker 还活着。
                // progress 有变化时 updateProgress 已顺带刷心跳，否则单独刷一次。
                if (!stage.equals(lastStage) || Math.abs(progress - lastProgress) > 0.02) {
                    jobService.updateProgress(jobId, progress,
                            stage.isEmpty() ? detail : stage);
                    lastStage = stage;
                    lastProgress = progress;
                } else {
                    jobService.touchHeartbeat(jobId);
                }

                if ("READY".equals(status)) {
                    jobService.markReady(jobId, nodeCount);
                    log.info("解析成功 job={} nodes={}", jobId, nodeCount);
                    return;
                }
                if ("FAILED".equals(status)) {
                    String err = st.path("error_message").asText("云端解析失败");
                    failOrRetry(jobId, err);
                    return;
                }
            }

            failOrRetry(jobId,
                    "解析超时（超过 " + props.getJobTimeoutMinutes() + " 分钟），已中止");
        } catch (InterruptedException exc) {
            Thread.currentThread().interrupt();
            jobService.markFailed(jobId, "任务被中断（服务可能正在关闭）");
        } catch (Exception exc) {
            log.error("执行异常 job={}", jobId, exc);
            failOrRetry(jobId, "执行异常：" + exc.getMessage());
        }
    }

    /**
     * 失败处理：先看还能不能重试。
     *
     * <p>重试决策交给队列（重试上限在那边配置），
     * 只有队列说「额度用完」才真正标 FAILED。
     */
    private void failOrRetry(String jobId, String error) {
        boolean willRetry = scheduler.retryOrGiveUp(jobId, error);
        if (!willRetry) {
            jobService.markFailed(jobId, error);
            log.warn("解析最终失败 job={} : {}", jobId, error);
        }
    }
}
