package com.digitalhuman.dto.admin;

import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.Data;

import java.time.OffsetDateTime;

/** 后台用户 DTO。 */
@Data
public class AdminUserDto {

    private String id;
    private String email;
    private String nickname;

    /** ADMIN | OPERATOR | EDITOR */
    private String role;

    /** 角色中文名，前端直接展示 */
    @JsonProperty("role_label")
    private String roleLabel;

    @JsonProperty("created_at")
    private OffsetDateTime createdAt;

    /** 该用户创建的课程数（EDITOR 的产出量） */
    @JsonProperty("course_count")
    private Long courseCount;
}
