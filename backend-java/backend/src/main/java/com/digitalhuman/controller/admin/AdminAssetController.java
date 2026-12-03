package com.digitalhuman.controller.admin;

import com.digitalhuman.exception.BusinessException;
import com.digitalhuman.repository.CourseRepository;
import com.digitalhuman.service.ZhiyanService;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.Map;
import java.util.stream.Collectors;

/**
 * 后台：资产孤儿数据清理。
 *
 * <p><b>为什么需要</b>：后台删课程时只删 MySQL + 知识点，
 * **不会删上传的视频文件**。跑一段时间 {@code data/uploads/} 会积累几百 MB 垃圾。
 * 实测一次清理释放了 357MB。
 *
 * <p>四类孤儿：
 * <ol>
 *   <li>{@code orphan_dirs} —— 磁盘有目录但 DB 无记录</li>
 *   <li>{@code empty_dirs} —— 空目录</li>
 *   <li>{@code missing_files} —— DB 有记录但磁盘文件丢失</li>
 *   <li>{@code orphan_assets} —— 资产绑定的课程已被删除</li>
 * </ol>
 *
 * <p>权限：仅 ADMIN。
 */
@Slf4j
@RestController
@RequestMapping("/api/admin/assets")
public class AdminAssetController {

    private final ZhiyanService zhiyan;
    private final CourseRepository courseRepo;
    private final ObjectMapper objectMapper;

    public AdminAssetController(ZhiyanService zhiyan,
                                CourseRepository courseRepo,
                                ObjectMapper objectMapper) {
        this.zhiyan = zhiyan;
        this.courseRepo = courseRepo;
        this.objectMapper = objectMapper;
    }

    /**
     * 预览孤儿数据（只读）。
     *
     * <p>把 MySQL 里所有课程 id 传给 Python —— Python 不连 MySQL，
     * 靠这个参数才能判断「资产绑定的课程是否已被删除」。
     */
    @GetMapping("/orphans")
    public ResponseEntity<Map<String, Object>> scan() {
        String path = "/api/assets/orphans?course_ids=" + validCourseIds();
        try {
            JsonNode data = zhiyan.get(path, Map.of());
            return ResponseEntity.ok(toMap(data));
        } catch (Exception exc) {
            throw new BusinessException(502, "扫描失败：" + brief(exc));
        }
    }

    /**
     * 清理孤儿数据。
     *
     * <p>默认 {@code dryRun=true} 只预览。真正删除必须
     * {@code dryRun=false&confirm=true} —— 双重确认防误操作。
     */
    @PostMapping("/orphans/clean")
    public ResponseEntity<Map<String, Object>> clean(
            @RequestParam(defaultValue = "true") boolean dryRun,
            @RequestParam(defaultValue = "false") boolean confirm) {

        if (!dryRun && !confirm) {
            throw new BusinessException(400,
                    "清理是破坏性操作。请先 dryRun=true 预览，"
                  + "确认后传 dryRun=false&confirm=true");
        }

        String path = String.format(
                "/api/assets/orphans/clean?dry_run=%s&course_ids=%s",
                dryRun, validCourseIds());
        try {
            JsonNode data = zhiyan.post(path, Map.of(), null);
            Map<String, Object> result = toMap(data);
            if (!dryRun) {
                log.warn("执行资产清理: {}", result);
            }
            return ResponseEntity.ok(result);
        } catch (Exception exc) {
            throw new BusinessException(502, "清理失败：" + brief(exc));
        }
    }

    /** 当前所有课程 id（逗号分隔）。 */
    private String validCourseIds() {
        return courseRepo.findAll().stream()
                .map(c -> c.getId().toString())
                .collect(Collectors.joining(","));
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> toMap(JsonNode node) {
        return objectMapper.convertValue(node, Map.class);
    }

    private static String brief(Exception exc) {
        String m = exc.getMessage();
        if (m == null) {
            return exc.getClass().getSimpleName();
        }
        return m.length() > 180 ? m.substring(0, 180) + "…" : m;
    }
}
