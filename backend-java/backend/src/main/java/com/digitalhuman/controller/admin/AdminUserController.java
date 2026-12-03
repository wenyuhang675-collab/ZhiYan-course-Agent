package com.digitalhuman.controller.admin;

import com.digitalhuman.dto.admin.AdminUserDto;
import com.digitalhuman.security.JwtAuthenticationFilter;
import com.digitalhuman.service.admin.AdminUserService;
import lombok.Data;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

/**
 * 后台：用户与角色管理。
 *
 * <p>权限：仅 ADMIN（在 {@code SecurityConfig} 里限制）。
 */
@Slf4j
@RestController
@RequestMapping("/api/admin/users")
public class AdminUserController {

    private final AdminUserService userService;

    public AdminUserController(AdminUserService userService) {
        this.userService = userService;
    }

    @GetMapping
    public ResponseEntity<List<AdminUserDto>> list() {
        return ResponseEntity.ok(userService.list());
    }

    @GetMapping("/stats")
    public ResponseEntity<Map<String, Long>> stats() {
        return ResponseEntity.ok(userService.stats());
    }

    /**
     * 修改用户角色。
     *
     * <p>请求体：{@code {"role": "OPERATOR"}}
     *
     * <p>会被拒绝的两种情况：
     * <ul>
     *   <li>改自己的角色 → 409</li>
     *   <li>把最后一个管理员降级 → 409</li>
     * </ul>
     */
    @PutMapping("/{userId}/role")
    public ResponseEntity<AdminUserDto> changeRole(
            @PathVariable String userId,
            @RequestBody ChangeRoleRequest req,
            @RequestAttribute(name = JwtAuthenticationFilter.USER_ID_ATTRIBUTE,
                              required = false) String currentUserId) {

        AdminUserDto dto = userService.changeRole(userId, req.getRole(), currentUserId);
        return ResponseEntity.ok(dto);
    }

    @Data
    public static class ChangeRoleRequest {
        private String role;
    }
}
