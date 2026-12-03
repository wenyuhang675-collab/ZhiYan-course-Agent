package com.digitalhuman.controller.admin;

import com.digitalhuman.dto.admin.CourseGroupDto;
import com.digitalhuman.dto.admin.CourseGroupRequest;
import com.digitalhuman.service.admin.AdminCourseGroupService;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/**
 * 后台：大课程（分类）管理。
 *
 * <p>权限：{@code /api/admin/**} 需要 ROLE_ADMIN（见 SecurityConfig）。
 */
@RestController
@RequestMapping("/api/admin/groups")
public class AdminCourseGroupController {

    private final AdminCourseGroupService service;

    public AdminCourseGroupController(AdminCourseGroupService service) {
        this.service = service;
    }

    @GetMapping
    public ResponseEntity<List<CourseGroupDto>> list() {
        return ResponseEntity.ok(service.list());
    }

    @GetMapping("/{id}")
    public ResponseEntity<CourseGroupDto> get(@PathVariable String id) {
        return ResponseEntity.ok(service.get(id));
    }

    @PostMapping
    public ResponseEntity<CourseGroupDto> create(@Valid @RequestBody CourseGroupRequest req) {
        return ResponseEntity.ok(service.create(req));
    }

    @PutMapping("/{id}")
    public ResponseEntity<CourseGroupDto> update(@PathVariable String id,
                                                 @Valid @RequestBody CourseGroupRequest req) {
        return ResponseEntity.ok(service.update(id, req));
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(@PathVariable String id) {
        service.delete(id);
        return ResponseEntity.ok().build();
    }
}
