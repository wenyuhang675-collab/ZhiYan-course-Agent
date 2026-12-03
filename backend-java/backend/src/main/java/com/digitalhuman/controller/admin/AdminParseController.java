package com.digitalhuman.controller.admin;

import com.digitalhuman.dto.admin.ParseRequest;
import com.digitalhuman.exception.BusinessException;
import com.digitalhuman.model.ParseJobEntity;
import com.digitalhuman.service.ParseQueueScheduler;
import com.digitalhuman.service.ParseJobService;
import com.digitalhuman.service.admin.AdminCourseService;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.HashMap;
import java.util.Map;

/**
 * 后台：解析任务管理。
 *
 * <p>三道防重复闸门都在这条链路上（见 {@link ParseJobService}）。
 */
@RestController
@RequestMapping("/api/admin")
public class AdminParseController {

    private final ParseJobService jobService;
    private final ParseQueueScheduler scheduler;
    private final AdminCourseService courseService;

    public AdminParseController(ParseJobService jobService,
                                ParseQueueScheduler scheduler,
                                AdminCourseService courseService) {
        this.jobService = jobService;
        this.scheduler = scheduler;
        this.courseService = courseService;
    }

    /**
     * 触发课程解析。
     *
     * <p>校验顺序（任一不过就 409）：
     * <ol>
     *   <li>该课程已有 QUEUED/RUNNING 任务</li>
     *   <li>视频已解析过且未 force</li>
     *   <li>expectedVersion 与当前版本不符</li>
     * </ol>
     *
     * <p>请求体示例：
     * <pre>
     * { "sectionId": "...", "force": false, "expectedVersion": 2 }
     * </pre>
     */
    @PostMapping("/courses/{courseId}/parse")
    public ResponseEntity<Map<String, Object>> parse(@PathVariable String courseId,
                                                     @Valid @RequestBody(required = false) ParseRequest req,
                                                     HttpServletRequest http) {
        ParseRequest r = req == null ? new ParseRequest() : req;
        String userId = (String) http.getAttribute("currentUserId");

        // 审核闸门：只有审核通过的课程才能触发解析（控制成本，一次约 ¥0.25）
        courseService.requireApprovedForParse(courseId);

        // 闸门校验 + 建任务（全部在事务内，行锁防并发）
        ParseJobEntity job = jobService.createJob(
                courseId,
                r.getSectionId(),
                r.getFileHash(),
                Boolean.TRUE.equals(r.getForce()),
                r.getExpectedVersion(),
                userId
        );

        // 异步执行：触发 Zhiyan 云端解析 + 轮询同步进度
        // 注：assetId 由上传接口写入 course_sections 后回填到 job，
        //     这里先取课程当前绑定的资产（如果有）。
        String assetId = courseService.resolveAssetId(courseId);
        if (assetId == null) {
            jobService.markFailed(job.getId(),
                    "该课程还没有上传视频。请先上传视频再触发解析。");
            throw new BusinessException(409,
                    "该课程还没有上传视频。请先在后台「课程详情 → 上传视频」。");
        }

        // 回填 assetId 后任务进入 QUEUED，由 ParseQueueScheduler 出队执行。
        // 不在这里直接跑 —— 并发控制统一交给队列，避免绕过并发上限。
        jobService.attachAsset(job.getId(), assetId, null);

        var qs = scheduler.status();
        int ahead = Math.max(0, qs.queued() - 1);   // 自己也算一个
        Map<String, Object> body = new HashMap<>();
        body.put("jobId", job.getId());
        body.put("status", ParseJobEntity.STATUS_QUEUED);
        body.put("version", job.getVersion());
        body.put("assetId", assetId);
        body.put("queueAhead", ahead);
        body.put("message", ahead > 0
                ? String.format("已加入队列，前面还有 %d 个任务，预计等待约 %d 秒",
                        ahead, ahead * 60)
                : "已加入队列，即将开始解析");
        return ResponseEntity.ok(body);
    }

    /** 查单个任务（前端轮询用）。 */
    @GetMapping("/jobs/{jobId}")
    public ResponseEntity<Map<String, Object>> job(@PathVariable String jobId) {
        ParseJobEntity j = jobService.getJob(jobId);
        return ResponseEntity.ok(toMap(j));
    }

    /** 取消任务（只能取消 QUEUED/RUNNING）。 */
    @PostMapping("/jobs/{jobId}/cancel")
    public ResponseEntity<Map<String, Object>> cancel(@PathVariable String jobId) {
        return ResponseEntity.ok(toMap(jobService.cancel(jobId)));
    }

    /** 任务看板：分页 + 按状态筛选。 */
    @GetMapping("/jobs")
    public ResponseEntity<Map<String, Object>> jobs(
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            @RequestParam(required = false) String status) {

        PageRequest pr = PageRequest.of(Math.max(0, page), Math.min(Math.max(1, size), 100));
        Page<ParseJobEntity> result = (status == null || status.isBlank())
                ? jobService.listJobs(pr)
                : jobService.listJobsByStatus(status, pr);

        Map<String, Object> body = new HashMap<>();
        body.put("total", result.getTotalElements());
        body.put("page", result.getNumber());
        body.put("size", result.getSize());
        body.put("items", result.getContent().stream().map(this::toMap).toList());
        return ResponseEntity.ok(body);
    }

    /** 任务统计（看板顶部）。 */
    @GetMapping("/jobs/stats")
    public ResponseEntity<Map<String, Object>> stats() {
        return ResponseEntity.ok(jobService.stats());
    }

    /**
     * 队列状态：排队数 / 运行数 / 并发上限。
     *
     * <p>前端用来展示「还有几个在排队」，运营据此判断是否需要等待。
     */
    @GetMapping("/jobs/queue")
    public ResponseEntity<Map<String, Object>> queueStatus() {
        var qs = scheduler.status();
        Map<String, Object> body = new HashMap<>();
        body.put("queued", qs.queued());
        body.put("running", qs.running());
        body.put("maxConcurrent", qs.maxConcurrent());
        body.put("inFlight", qs.inFlight());
        body.put("available", Math.max(0, qs.maxConcurrent() - qs.running()));
        return ResponseEntity.ok(body);
    }

    private Map<String, Object> toMap(ParseJobEntity j) {
        Map<String, Object> m = new HashMap<>();
        m.put("id", j.getId());
        m.put("courseId", j.getCourseId());
        m.put("sectionId", j.getSectionId());
        m.put("assetId", j.getAssetId());
        m.put("status", j.getStatus());
        m.put("progress", j.getProgress());
        m.put("stage", j.getStage());
        m.put("nodeCount", j.getNodeCount());
        m.put("error", j.getError());
        m.put("version", j.getVersion());
        // 队列相关（2026-12-03）
        m.put("attempt", j.getAttempt());
        m.put("heartbeatAt", j.getHeartbeatAt());
        m.put("queuePosition", j.getQueuePosition());
        m.put("startedAt", j.getStartedAt());
        m.put("finishedAt", j.getFinishedAt());
        m.put("createdAt", j.getCreatedAt());
        return m;
    }
}
