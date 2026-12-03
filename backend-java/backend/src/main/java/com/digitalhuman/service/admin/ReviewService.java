package com.digitalhuman.service.admin;

import com.digitalhuman.exception.BusinessException;
import com.digitalhuman.model.CourseEntity;
import com.digitalhuman.repository.CourseRepository;
import jakarta.transaction.Transactional;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * 内容审核（OPERATOR 职责）。
 *
 * <p>流程：
 * <pre>
 * EDITOR 上传 → PENDING
 *   ├─ OPERATOR 通过 → APPROVED（可触发解析，前台可见）
 *   ├─ OPERATOR 驳回 → REJECTED（需重新上传）
 *   └─ OPERATOR 下架（已通过的）→ OFFLINE（前台不可见，数据保留）
 * </pre>
 *
 * <p><b>为什么审核是必需环节</b>：一次云端解析约 ¥0.25。
 * 若任何后台用户都能直接触发，误传 100 个垃圾视频就是 ¥25。
 * 把「解析」放在「审核通过」之后，等于把成本闸门放在人工确认之后。
 */
@Slf4j
@Service
public class ReviewService {

    private final CourseRepository courseRepo;

    public ReviewService(CourseRepository courseRepo) {
        this.courseRepo = courseRepo;
    }

    /** 待审核列表（PENDING），按创建时间升序（先传的先审）。 */
    public List<CourseEntity> pending() {
        return courseRepo.findAll().stream()
                .filter(c -> CourseEntity.REVIEW_PENDING.equals(c.getReviewStatus()))
                .sorted((a, b) -> a.getCreatedAt().compareTo(b.getCreatedAt()))
                .toList();
    }

    /** 已审核列表（APPROVED / REJECTED / OFFLINE），按审核时间倒序。 */
    public List<CourseEntity> reviewed() {
        return courseRepo.findAll().stream()
                .filter(c -> !CourseEntity.REVIEW_PENDING.equals(c.getReviewStatus()))
                .sorted((a, b) -> {
                    OffsetDateTime ta = a.getReviewedAt();
                    OffsetDateTime tb = b.getReviewedAt();
                    if (ta == null) return 1;
                    if (tb == null) return -1;
                    return tb.compareTo(ta);
                })
                .toList();
    }

    /** 审核通过：允许触发解析。 */
    @Transactional
    public CourseEntity approve(String courseId, String reviewerId, String note) {
        CourseEntity c = load(courseId);
        requireStatus(c, CourseEntity.REVIEW_PENDING, "审核通过");

        // 通过前必须已上传视频，否则解析会失败
        boolean hasVideo = courseRepo.findById(c.getId())
                .map(x -> x.getSections() != null && x.getSections().stream()
                        .anyMatch(s -> s.getVideoUrl() != null && !s.getVideoUrl().isBlank()))
                .orElse(false);
        if (!hasVideo) {
            throw new BusinessException(409,
                    "该课程还没有上传视频，无法审核通过。请先让上传者绑定视频。");
        }

        c.setReviewStatus(CourseEntity.REVIEW_APPROVED);
        c.setReviewNote(note);
        c.setReviewedBy(reviewerId);
        c.setReviewedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        courseRepo.save(c);
        log.info("审核通过 course={} by={}", courseId, reviewerId);
        return c;
    }

    /** 驳回：必须说明原因，上传者据此修改。 */
    @Transactional
    public CourseEntity reject(String courseId, String reviewerId, String note) {
        if (note == null || note.isBlank()) {
            throw new BusinessException(400, "驳回必须填写原因，便于上传者修改");
        }
        CourseEntity c = load(courseId);
        requireStatus(c, CourseEntity.REVIEW_PENDING, "驳回");

        c.setReviewStatus(CourseEntity.REVIEW_REJECTED);
        c.setReviewNote(note);
        c.setReviewedBy(reviewerId);
        c.setReviewedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        courseRepo.save(c);
        log.info("审核驳回 course={} by={} note={}", courseId, reviewerId, note);
        return c;
    }

    /**
     * 下架：已通过的课程撤下。
     *
     * <p>数据保留，只是前台不可见。可以再次 approve 恢复。
     */
    @Transactional
    public CourseEntity offline(String courseId, String reviewerId, String note) {
        CourseEntity c = load(courseId);
        if (!CourseEntity.REVIEW_APPROVED.equals(c.getReviewStatus())) {
            throw new BusinessException(409,
                    "只有审核通过的课程才能下架，当前状态：" + label(c.getReviewStatus()));
        }
        c.setReviewStatus(CourseEntity.REVIEW_OFFLINE);
        c.setReviewNote(note);
        c.setReviewedBy(reviewerId);
        c.setReviewedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        courseRepo.save(c);
        log.info("课程下架 course={} by={}", courseId, reviewerId);
        return c;
    }

    /** 重新上架（OFFLINE → APPROVED）。 */
    @Transactional
    public CourseEntity reOnline(String courseId, String reviewerId) {
        CourseEntity c = load(courseId);
        if (!CourseEntity.REVIEW_OFFLINE.equals(c.getReviewStatus())) {
            throw new BusinessException(409,
                    "只有已下架的课程才能重新上架，当前状态：" + label(c.getReviewStatus()));
        }
        c.setReviewStatus(CourseEntity.REVIEW_APPROVED);
        c.setReviewedBy(reviewerId);
        c.setReviewedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        courseRepo.save(c);
        return c;
    }

    /** 审核统计。 */
    public Map<String, Long> stats() {
        List<CourseEntity> all = courseRepo.findAll();
        return Map.of(
                "pending", all.stream()
                        .filter(c -> CourseEntity.REVIEW_PENDING.equals(c.getReviewStatus())).count(),
                "approved", all.stream()
                        .filter(c -> CourseEntity.REVIEW_APPROVED.equals(c.getReviewStatus())).count(),
                "rejected", all.stream()
                        .filter(c -> CourseEntity.REVIEW_REJECTED.equals(c.getReviewStatus())).count(),
                "offline", all.stream()
                        .filter(c -> CourseEntity.REVIEW_OFFLINE.equals(c.getReviewStatus())).count(),
                "total", (long) all.size());
    }

    // ---------------------------------------------------------------- 内部

    private CourseEntity load(String courseId) {
        return courseRepo.findById(UUID.fromString(courseId))
                .orElseThrow(() -> new BusinessException(404, "课程不存在: " + courseId));
    }

    private void requireStatus(CourseEntity c, String expect, String action) {
        if (!expect.equals(c.getReviewStatus())) {
            throw new BusinessException(409,
                    "当前状态为「" + label(c.getReviewStatus()) + "」，无法执行「" + action + "」");
        }
    }

    private static String label(String status) {
        if (status == null) {
            return "未知";
        }
        if (CourseEntity.REVIEW_PENDING.equals(status)) {
            return "待审核";
        }
        if (CourseEntity.REVIEW_APPROVED.equals(status)) {
            return "已通过";
        }
        if (CourseEntity.REVIEW_REJECTED.equals(status)) {
            return "已驳回";
        }
        if (CourseEntity.REVIEW_OFFLINE.equals(status)) {
            return "已下架";
        }
        return status;
    }
}
