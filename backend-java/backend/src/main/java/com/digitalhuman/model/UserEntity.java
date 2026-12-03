package com.digitalhuman.model;

import jakarta.persistence.*;
import lombok.Getter;
import lombok.Setter;

import java.time.OffsetDateTime;
import java.util.UUID;

/**
 * 用户。
 *
 * <p>角色（2026-12-03 新增）：
 * <ul>
 *   <li>{@code ADMIN} —— 管理员，全部权限</li>
 *   <li>{@code OPERATOR} —— 运营，审核上传内容 + 触发解析</li>
 *   <li>{@code EDITOR} —— 后台用户，上传视频 + 编辑课程信息</li>
 * </ul>
 *
 * <p><b>默认 EDITOR</b>：新注册用户默认最低后台权限，
 * 升级需管理员手动操作（最小权限原则）。
 * 不打算做后台的用户，即使有 EDITOR 角色也进不了审核/解析等关键操作。
 */
@Entity
@Table(name = "users")
@Getter
@Setter
public class UserEntity {

    /** 管理员：全部权限 */
    public static final String ROLE_ADMIN = "ADMIN";
    /** 运营：审核 + 解析 */
    public static final String ROLE_OPERATOR = "OPERATOR";
    /** 后台用户：上传 + 编辑 */
    public static final String ROLE_EDITOR = "EDITOR";

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    @Column(columnDefinition = "char(36)")
    private UUID id;

    @Column(nullable = false, unique = true)
    private String email;

    @Column(nullable = false)
    private String passwordHash;

    @Column
    private String nickname;

    /** ADMIN | OPERATOR | EDITOR */
    @Column(nullable = false, length = 16)
    private String role = ROLE_EDITOR;

    @Column(nullable = false)
    private OffsetDateTime createdAt;

    /** 是否有后台访问权限（三种角色都算）。 */
    public boolean canAccessAdmin() {
        return ROLE_ADMIN.equals(role)
                || ROLE_OPERATOR.equals(role)
                || ROLE_EDITOR.equals(role);
    }
}
