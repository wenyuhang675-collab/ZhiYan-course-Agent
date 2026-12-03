package com.digitalhuman.service;

import com.digitalhuman.model.ParseJobEntity;
import com.digitalhuman.service.admin.AdminCourseService;
import com.digitalhuman.service.ZhiyanService;
import com.fasterxml.jackson.databind.JsonNode;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

import java.util.Map;

/**
 * 解析执行器：把 Spring 侧的任务与 Zhiyan 侧的云端解析串起来。
 *
 * <p>流程：
 * <pre>
 * ① 后台点「开始解析」
 * ② createJob 建任务（三道闸门校验）→ QUEUED
 * ③ 本类异步执行：
 *      - 调 Zhiyan POST /api/assets/{assetId}/analyze 触发云端解析
 *      - 每 2 秒轮询 GET /api/assets/{assetId}/status
 *      - 同步任务进度到 parse_jobs
 *      - READY → markReady；FAILED → markFailed（失败即停，不回退本地）
 * </pre>
 *
 * <p><b>关键：失败即停。</b>2026-12-03 决策 —— 云端失败不回退本地，
 * 因为本地 ASR 在 CPU 上要 319 秒，回退会把「失败」变成「慢 10 倍的成功」，
 * 反而掩盖真实问题。
 */
@Slf4j
@Service
public class ParseExecutor {

    private static final long POLL_INTERVAL_MS = 2000L;
    private static final long MAX_WAIT_MS = 20 * 60 * 1000L;  // 20 分钟上限

    private final ParseJobService jobService;
    private final ZhiyanService zhiyan;
    private final AdminCourseService courseService;

    public ParseExecutor(ParseJobService jobService,
                         ZhiyanService zhiyan,
                         AdminCourseService courseService) {
        this.jobService = jobService;
        this.zhiyan = zhiyan;
        this.courseService = courseService;
    }

    /**
     * 异步执行解析（@Async 需要启动类加 @EnableAsync）。
     *
     * @param jobId  任务 id
     * @param assetId Zhiyan 侧资产 id（上传接口返回）
     */
    @Async
    public void execute(String jobId, String assetId) {
        log.info("开始执行解析 job={} asset={}", jobId, assetId);
        try {
            jobService.markRunning(jobId, assetId);

            // ① 触发 Zhiyan 侧解析
            try {
                zhiyan.post("/api/assets/" + assetId + "/analyze", Map.of(), null);
            } catch (Exception exc) {
                jobService.markFailed(jobId, "触发解析失败：" + exc.getMessage());
                return;
            }

            // ② 轮询状态
            long deadline = System.currentTimeMillis() + MAX_WAIT_MS;
            String lastStage = null;
            double lastProgress = -1;

            while (System.currentTimeMillis() < deadline) {
                Thread.sleep(POLL_INTERVAL_MS);

                JsonNode st;
                try {
                    st = zhiyan.get("/api/assets/" + assetId + "/status", Map.of(), null);
                } catch (Exception exc) {
                    log.warn("轮询失败 job={} : {}", jobId, exc.getMessage());
                    continue;
                }

                String status = st.path("status").asText("");
                double progress = st.path("progress").asDouble(0);
                String stage = st.path("stage").asText("");
                String detail = st.path("stage_detail").asText("");
                int nodeCount = st.path("node_count").asInt(0);

                if (!stage.equals(lastStage) || Math.abs(progress - lastProgress) > 0.02) {
                    jobService.updateProgress(jobId, progress,
                            stage.isEmpty() ? detail : stage);
                    lastStage = stage;
                    lastProgress = progress;
                }

                if ("READY".equals(status)) {
                    jobService.markReady(jobId, nodeCount);
                    log.info("解析成功 job={} nodes={}", jobId, nodeCount);
                    return;
                }
                if ("FAILED".equals(status)) {
                    String err = st.path("error_message").asText("解析失败");
                    jobService.markFailed(jobId, err);
                    log.warn("解析失败 job={} : {}", jobId, err);
                    return;
                }
            }

            jobService.markFailed(jobId, "解析超时（超过 20 分钟），已中止");
        } catch (InterruptedException exc) {
            Thread.currentThread().interrupt();
            jobService.markFailed(jobId, "任务被中断");
        } catch (Exception exc) {
            log.error("解析执行异常 job={}", jobId, exc);
            jobService.markFailed(jobId, "执行异常：" + exc.getMessage());
        }
    }
}
