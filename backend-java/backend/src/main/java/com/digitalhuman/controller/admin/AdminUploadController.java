package com.digitalhuman.controller.admin;

import com.digitalhuman.exception.BusinessException;
import com.digitalhuman.service.admin.AdminCourseService;
import com.digitalhuman.service.admin.AdminUploadService;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

import java.util.HashMap;
import java.util.Map;

/**
 * 后台：视频上传。
 *
 * <p>上传只是「搬运」——真正落盘、校验、建资产记录都在 Python 侧
 * （{@code POST /api/assets/upload}）。Java 这层做三件事：
 *
 * <ol>
 *   <li><b>权限</b>：{@code /api/admin/**} 要登录</li>
 *   <li><b>大小预检</b>：超过 DashScope 100MB 限制时提前拒绝，
 *       不要等传到 Python 再报错（省一次大文件传输）</li>
 *   <li><b>回写绑定</b>：上传成功后把 assetId 绑定到课程小节，
 *       并回填 parse_jobs 的 asset_id / file_hash</li>
 * </ol>
 *
 * <p><b>为什么不在 Java 侧落盘</b>：知识点、解析状态、缓存都在 Python 侧，
 * 视频若存在 Java 侧就要跨进程读文件。让视频跟着解析服务走，单一事实源。
 */
@Slf4j
@RestController
@RequestMapping("/api/admin")
public class AdminUploadController {

    /** DashScope 单文件上限 100MB；这里留 5MB 余量给容器开销。 */
    private static final long MAX_UPLOAD_BYTES = 105L * 1024 * 1024;

    /** 允许的视频扩展名。 */
    private static final java.util.Set<String> ALLOWED_EXT =
            java.util.Set.of(".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".m4v");

    private final AdminUploadService uploadService;
    private final AdminCourseService courseService;

    public AdminUploadController(AdminUploadService uploadService,
                                 AdminCourseService courseService) {
        this.uploadService = uploadService;
        this.courseService = courseService;
    }

    /**
     * 上传视频到指定课程的某个小节。
     *
     * <p>成功后会：
     * <ul>
     *   <li>在 Python 侧创建资产（返回 assetId）</li>
     *   <li>把 assetId 写入 {@code course_sections.video_url}（形如 {@code asset://xxxx}）</li>
     *   <li>返回该资产的状态，前端可据此展示「待解析」</li>
     * </ul>
     *
     * <p>前端调用示例：
     * <pre>
     * const form = new FormData();
     * form.append("file", file);
     * await fetch(`/api/admin/courses/${courseId}/upload?sectionId=${sectionId}`, {
     *   method: "POST", headers: { Authorization: `Bearer ${token}` }, body: form
     * });
     * </pre>
     */
    @PostMapping("/courses/{courseId}/upload")
    public ResponseEntity<Map<String, Object>> upload(
            @PathVariable String courseId,
            @RequestParam(required = false) String sectionId,
            @RequestParam(defaultValue = "false") boolean autoAnalyze,
            @RequestPart("file") MultipartFile file) {

        // ---------- ① 前置校验（失败不浪费带宽/时间） ----------
        if (file == null || file.isEmpty()) {
            throw new BusinessException(400, "上传文件为空");
        }

        String filename = file.getOriginalFilename() == null
                ? "video.mp4" : file.getOriginalFilename();
        String ext = extOf(filename);
        if (!ALLOWED_EXT.contains(ext)) {
            throw new BusinessException(400,
                    "不支持的格式 " + ext + "，支持：" + String.join(", ", ALLOWED_EXT));
        }

        long size = file.getSize();
        if (size > MAX_UPLOAD_BYTES) {
            throw new BusinessException(413,
                    String.format("文件 %.1fMB 超过上限 %.0fMB（DashScope 单文件限制 100MB）",
                            size / 1024.0 / 1024.0, MAX_UPLOAD_BYTES / 1024.0 / 1024.0));
        }

        // ---------- ② 课程必须存在 ----------
        String secId = sectionId;
        if (secId == null || secId.isBlank()) {
            secId = courseService.firstSectionId(courseId);
            if (secId == null) {
                throw new BusinessException(404, "该课程没有小节，无法绑定视频");
            }
        }

        // ---------- ③ 转发到 Python ----------
        Map<String, Object> result = uploadService.uploadToPython(
                file, courseId, autoAnalyze);

        // Python 返回的资产字段名是 id（不是 asset_id）
        Object rawId = result.get("id");
        if (rawId == null) {
            rawId = result.get("asset_id");     // 兼容另一种命名
        }
        String assetId = rawId == null ? "" : String.valueOf(rawId);
        if (assetId.isBlank() || "null".equals(assetId)) {
            throw new BusinessException(502,
                    "Python 侧未返回资产 id，上传可能未成功：" + result);
        }

        // ---------- ④ 绑定到课程小节 ----------
        String videoUrl = "asset://" + assetId;
        String fileHash = uploadService.sha256Of(file);
        courseService.bindVideoUrl(courseId, secId, videoUrl, 0.0, fileHash);

        log.info("上传完成 course={} section={} asset={} size={}MB speed={}",
                courseId, secId, assetId, size / 1024 / 1024,
                result.getOrDefault("upload_sec", "-"));

        Map<String, Object> body = new HashMap<>(result);
        body.put("assetId", assetId);
        body.put("sectionId", secId);
        body.put("videoUrl", videoUrl);
        body.put("fileHash", fileHash);
        body.put("sizeBytes", size);
        body.put("message", "上传成功，可点击「开始解析」");
        return ResponseEntity.ok(body);
    }

    /** 查询某课程已上传资产的状态（代理 Python，供前端展示解析进度）。 */
    @GetMapping("/assets/{assetId}/status")
    public ResponseEntity<Map<String, Object>> assetStatus(@PathVariable String assetId) {
        return ResponseEntity.ok(uploadService.statusOf(assetId));
    }

    private static String extOf(String name) {
        int i = name.lastIndexOf('.');
        return i < 0 ? "" : name.substring(i).toLowerCase();
    }
}
