package com.digitalhuman.controller.admin;

import com.digitalhuman.dto.admin.AdminCourseDto;
import com.digitalhuman.security.JwtAuthenticationFilter;
import com.digitalhuman.service.admin.ReviewService;
import jakarta.validation.constraints.NotBlank;
import lombok.Data;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

/**
 * 后台：内容审核。
 *
 * <p>权限：OPERATOR（含 ADMIN，见 {@code SecurityConfig}）。
 */
@Slf4j
@RestController
@RequestMapping("/api/admin/review")
public class ReviewController {

    private final ReviewService reviewService;

    public ReviewController(ReviewService reviewService) {
        this.reviewService = reviewService;
    }

    /** 待审核列表（按上传时间升序，先传先审）。 */
    @GetMapping("/pending")
    public ResponseEntity<List<Map<String, Object>>> pending() {
        List<Map<String, Object>> list = reviewService.pending().stream()
                .map(this::brief)
                .toList();
        return ResponseEntity.ok(list);
    }

    /** 已审核列表。 */
    @GetMapping("/reviewed")
    public ResponseEntity<List<Map<String, Object>>> reviewed() {
        List<Map<String, Object>> list = reviewService.reviewed().stream()
                .map(this::brief)
                .toList();
        return ResponseEntity.ok(list);
    }

    @GetMapping("/stats")
    public ResponseEntity<Map<String, Long>> stats() {
        return ResponseEntity.ok(reviewService.stats());
    }

    /** 审核通过（允许触发解析）。 */
    @PostMapping("/{courseId}/approve")
    public ResponseEntity<Map<String, Object>> approve(
            @PathVariable String courseId,
            @RequestBody(required = false) ReviewRequest req,
            @RequestAttribute(name = JwtAuthenticationFilter.USER_ID_ATTRIBUTE,
                              required = false) String reviewerId) {
        String note = req == null ? null : req.getNote();
        return ResponseEntity.ok(brief(reviewService.approve(courseId, reviewerId, note)));
    }

    /** 驳回（必须填原因）。 */
    @PostMapping("/{courseId}/reject")
    public ResponseEntity<Map<String, Object>> reject(
            @PathVariable String courseId,
            @RequestBody ReviewRequest req,
            @RequestAttribute(name = JwtAuthenticationFilter.USER_ID_ATTRIBUTE,
                              required = false) String reviewerId) {
        return ResponseEntity.ok(brief(reviewService.reject(courseId, reviewerId, req.getNote())));
    }

    /** 下架。 */
    @PostMapping("/{courseId}/offline")
    public ResponseEntity<Map<String, Object>> offline(
            @PathVariable String courseId,
            @RequestBody(required = false) ReviewRequest req,
            @RequestAttribute(name = JwtAuthenticationFilter.USER_ID_ATTRIBUTE,
                              required = false) String reviewerId) {
        String note = req == null ? null : req.getNote();
        return ResponseEntity.ok(brief(reviewService.offline(courseId, reviewerId, note)));
    }

    /** 重新上架。 */
    @PostMapping("/{courseId}/re-online")
    public ResponseEntity<Map<String, Object>> reOnline(
            @PathVariable String courseId,
            @RequestAttribute(name = JwtAuthenticationFilter.USER_ID_ATTRIBUTE,
                              required = false) String reviewerId) {
        return ResponseEntity.ok(brief(reviewService.reOnline(courseId, reviewerId)));
    }

    // ---------------------------------------------------------------- 内部

    private Map<String, Object> brief(com.digitalhuman.model.CourseEntity c) {
        return Map.of(
                "id", c.getId().toString(),
                "code", c.getCode() == null ? "" : c.getCode(),
                "title", c.getTitle(),
                "group_id", c.getGroupId() == null ? "" : c.getGroupId(),
                "review_status", c.getReviewStatus(),
                "review_note", c.getReviewNote() == null ? "" : c.getReviewNote(),
                "owner_id", c.getOwnerId() == null ? "" : c.getOwnerId(),
                "created_at", c.getCreatedAt() == null ? "" : c.getCreatedAt().toString(),
                "reviewed_at", c.getReviewedAt() == null ? "" : c.getReviewedAt().toString());
    }

    @Data
    public static class ReviewRequest {
        private String note;
    }
}
