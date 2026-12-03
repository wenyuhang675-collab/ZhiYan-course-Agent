package com.digitalhuman.controller.admin;

import com.digitalhuman.dto.admin.AdminCourseDto;
import com.digitalhuman.dto.admin.AdminCourseRequest;
import com.digitalhuman.service.admin.AdminCourseService;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * 后台：课程（子课程）管理。
 *
 * <p>层级：course_group → <b>courses</b> → course_sections → video_nodes
 *
 * <p>注意：课程与视频是 1:1 绑定（每个课程自动创建一个空小节），
 * 视频 URL 全局唯一 —— 这是防「反复改同一课程」的数据层保证。
 */
@RestController
@RequestMapping("/api/admin/courses")
public class AdminCourseController {

    private final AdminCourseService service;
    private final com.digitalhuman.service.ZhiyanService zhiyanService;

    public AdminCourseController(AdminCourseService service,
                                 com.digitalhuman.service.ZhiyanService zhiyanService) {
        this.service = service;
        this.zhiyanService = zhiyanService;
    }

    /**
     * 课程列表。
     *
     * @param groupId 可选，按大课程筛选
     */
    @GetMapping
    public ResponseEntity<List<AdminCourseDto>> list(
            @RequestParam(required = false) String groupId) {
        return ResponseEntity.ok(service.list(groupId));
    }

    @GetMapping("/{id}")
    public ResponseEntity<AdminCourseDto> get(@PathVariable String id) {
        return ResponseEntity.ok(service.get(id));
    }

    @PostMapping
    public ResponseEntity<AdminCourseDto> create(
            @Valid @RequestBody AdminCourseRequest req,
            @RequestAttribute(name = com.digitalhuman.security.JwtAuthenticationFilter.USER_ID_ATTRIBUTE,
                              required = false) String ownerId) {
        return ResponseEntity.ok(service.create(req, ownerId));
    }

    @PutMapping("/{id}")
    public ResponseEntity<AdminCourseDto> update(@PathVariable String id,
                                                 @Valid @RequestBody AdminCourseRequest req) {
        return ResponseEntity.ok(service.update(id, req));
    }

    /**
     * 删除课程（含同步清理知识库）。
     *
     * <p>会删三处：
     * <ol>
     *   <li>MySQL：courses + course_sections</li>
     *   <li>SQLite：video_courses + video_nodes</li>
     *   <li>Chroma：该课程的向量索引</li>
     * </ol>
     *
     * <p>有解析任务进行中时返回 409，避免删掉正在写的数据。
     */
    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(@PathVariable String id) {
        service.deleteWithKnowledgeBase(id, zhiyanService);
        return ResponseEntity.ok().build();
    }

    /**
     * 绑定视频到课程的小节。
     *
     * <p>视频 URL 全局唯一：若已被其他课程绑定，返回 409 并提示是哪门课。
     */
    @PostMapping("/{id}/sections/{sectionId}/video")
    public ResponseEntity<Void> bindVideo(@PathVariable String id,
                                          @PathVariable String sectionId,
                                          @RequestBody BindVideoRequest req) {
        service.bindVideo(id, sectionId, req.getVideoUrl(),
                req.getDuration() == null ? 0 : req.getDuration());
        return ResponseEntity.ok().build();
    }

    /** 绑定视频请求体。 */
    @lombok.Data
    public static class BindVideoRequest {
        private String videoUrl;
        private Double duration;
    }
}
