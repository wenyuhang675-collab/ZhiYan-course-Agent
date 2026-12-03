package com.digitalhuman.dto;

import lombok.Builder;
import lombok.Data;

import java.util.UUID;

@Data
@Builder
public class AuthResponse {
    private String token;
    private UUID userId;
    private String email;
    private String nickname;

    /**
     * 角色：ADMIN | OPERATOR | EDITOR
     *
     * <p>前端据此决定显示哪些菜单。**不能作为鉴权依据**——
     * 真正的权限在后端按 {@code SecurityContext} 里的 authorities 判断。
     */
    private String role;
}
