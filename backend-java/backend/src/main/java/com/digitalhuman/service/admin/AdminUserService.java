package com.digitalhuman.service.admin;

import com.digitalhuman.dto.admin.AdminUserDto;
import com.digitalhuman.exception.BusinessException;
import com.digitalhuman.model.CourseEntity;
import com.digitalhuman.model.UserEntity;
import com.digitalhuman.repository.CourseRepository;
import com.digitalhuman.repository.UserRepository;
import jakarta.transaction.Transactional;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * 后台用户管理（仅 ADMIN 可调，权限在 SecurityConfig 里限制）。
 *
 * <p>关键约束：
 * <ol>
 *   <li>不能把最后一个管理员降级（否则系统再也没有人能管权限）</li>
 *   <li>不能改自己的角色（防止误操作把自己锁死）</li>
 *   <li>角色白名单校验，拒绝任意字符串</li>
 * </ol>
 */
@Slf4j
@Service
public class AdminUserService {

    private static final Set<String> VALID_ROLES = Set.of(
            UserEntity.ROLE_ADMIN, UserEntity.ROLE_OPERATOR, UserEntity.ROLE_EDITOR);

    private static final Map<String, String> ROLE_LABELS = Map.of(
            UserEntity.ROLE_ADMIN, "管理员",
            UserEntity.ROLE_OPERATOR, "运营",
            UserEntity.ROLE_EDITOR, "后台用户");

    private final UserRepository userRepo;
    private final CourseRepository courseRepo;

    public AdminUserService(UserRepository userRepo, CourseRepository courseRepo) {
        this.userRepo = userRepo;
        this.courseRepo = courseRepo;
    }

    public List<AdminUserDto> list() {
        List<CourseEntity> courses = courseRepo.findAll();
        return userRepo.findAll().stream()
                .sorted((a, b) -> {
                    // 管理员在前，再按创建时间
                    int ra = roleWeight(a.getRole());
                    int rb = roleWeight(b.getRole());
                    if (ra != rb) {
                        return Integer.compare(ra, rb);
                    }
                    return a.getCreatedAt().compareTo(b.getCreatedAt());
                })
                .map(u -> toDto(u, courses))
                .toList();
    }

    /**
     * 修改用户角色。
     *
     * @param targetUserId  被修改的用户
     * @param newRole       新角色（ADMIN/OPERATOR/EDITOR）
     * @param currentUserId 操作者 id（用于禁止改自己 + 保护最后一个管理员）
     */
    @Transactional
    public AdminUserDto changeRole(String targetUserId, String newRole, String currentUserId) {
        String role = newRole == null ? "" : newRole.trim().toUpperCase();
        if (!VALID_ROLES.contains(role)) {
            throw new BusinessException(400,
                    "非法角色 " + newRole + "，只能是 ADMIN / OPERATOR / EDITOR");
        }

        UserEntity user = userRepo.findById(UUID.fromString(targetUserId))
                .orElseThrow(() -> new BusinessException(404, "用户不存在: " + targetUserId));

        // 禁止改自己：防止管理员误把自己降级，之后没人能改回来
        if (targetUserId.equals(currentUserId)) {
            throw new BusinessException(409,
                    "不能修改自己的角色。如需调整，请让另一位管理员操作。");
        }

        // 保护最后一个管理员
        if (UserEntity.ROLE_ADMIN.equals(user.getRole())
                && !UserEntity.ROLE_ADMIN.equals(role)) {
            long adminCount = userRepo.findAll().stream()
                    .filter(u -> UserEntity.ROLE_ADMIN.equals(u.getRole()))
                    .count();
            if (adminCount <= 1) {
                throw new BusinessException(409,
                        "系统至少需要保留一个管理员，不能把最后一个管理员降级。");
            }
        }

        String old = user.getRole();
        user.setRole(role);
        userRepo.save(user);
        log.info("修改角色 user={} {} -> {} by={}", user.getEmail(), old, role, currentUserId);

        return toDto(user, courseRepo.findAll());
    }

    /** 统计各角色人数（后台首页用）。 */
    public Map<String, Long> stats() {
        List<UserEntity> all = userRepo.findAll();
        return Map.of(
                "admin", all.stream().filter(u -> UserEntity.ROLE_ADMIN.equals(u.getRole())).count(),
                "operator", all.stream().filter(u -> UserEntity.ROLE_OPERATOR.equals(u.getRole())).count(),
                "editor", all.stream().filter(u -> UserEntity.ROLE_EDITOR.equals(u.getRole())).count(),
                "total", (long) all.size());
    }

    private static int roleWeight(String role) {
        if (UserEntity.ROLE_ADMIN.equals(role)) {
            return 0;
        }
        if (UserEntity.ROLE_OPERATOR.equals(role)) {
            return 1;
        }
        return 2;
    }

    private AdminUserDto toDto(UserEntity u, List<CourseEntity> courses) {
        AdminUserDto dto = new AdminUserDto();
        dto.setId(u.getId().toString());
        dto.setEmail(u.getEmail());
        dto.setNickname(u.getNickname());
        dto.setRole(u.getRole());
        dto.setRoleLabel(ROLE_LABELS.getOrDefault(u.getRole(), u.getRole()));
        dto.setCreatedAt(u.getCreatedAt());
        dto.setCourseCount(courses.stream()
                .filter(c -> u.getId().toString().equals(c.getOwnerId()))
                .count());
        return dto;
    }
}
