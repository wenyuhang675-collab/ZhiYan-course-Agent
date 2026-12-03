package com.digitalhuman.service;

import com.digitalhuman.model.UserEntity;
import com.digitalhuman.repository.UserRepository;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.List;

/**
 * 从数据库加载用户及其角色。
 *
 * <p><b>2026-12-03 关键改动</b>：原来所有用户都被硬编码成 {@code roles("USER")}，
 * 导致无法区分管理员/运营/后台用户。现在按 {@code users.role} 授予权限。
 *
 * <p>授予规则：
 * <ul>
 *   <li>所有用户都带 {@code ROLE_USER}（普通学习者能力）</li>
 *   <li>{@code EDITOR/OPERATOR/ADMIN} 额外授予同名 Spring 角色</li>
 *   <li>ADMIN 额外再授予 {@code ROLE_OPERATOR} 和 {@code ROLE_EDITOR}，
 *       因为管理员天然拥有下级权限（避免配置里到处写 hasAnyRole）</li>
 * </ul>
 *
 * <p><b>为什么从数据库读而不是从 JWT claim 读</b>：改角色后立即生效，
 * 不用等对方 token 过期。
 */
@Service
public class UserDetailsServiceImpl implements UserDetailsService {

    private final UserRepository userRepository;

    public UserDetailsServiceImpl(UserRepository userRepository) {
        this.userRepository = userRepository;
    }

    @Override
    public UserDetails loadUserByUsername(String username) throws UsernameNotFoundException {
        UserEntity user = userRepository.findByEmail(username)
                .orElseThrow(() -> new UsernameNotFoundException("用户不存在: " + username));

        return org.springframework.security.core.userdetails.User.builder()
                .username(user.getEmail())
                .password(user.getPasswordHash())
                .authorities(buildAuthorities(user.getRole()))
                .build();
    }

    /**
     * 按角色构建权限列表。
     *
     * <p>管理员包含下级角色的权限，这样 SecurityConfig 里不用写
     * {@code hasAnyRole("ADMIN","OPERATOR")} 这类冗余表达式。
     */
    public static List<GrantedAuthority> buildAuthorities(String role) {
        List<GrantedAuthority> list = new ArrayList<>();
        list.add(new SimpleGrantedAuthority("ROLE_USER"));

        String r = role == null ? UserEntity.ROLE_EDITOR : role.trim().toUpperCase();

        if (UserEntity.ROLE_ADMIN.equals(r)) {
            list.add(new SimpleGrantedAuthority("ROLE_EDITOR"));
            list.add(new SimpleGrantedAuthority("ROLE_OPERATOR"));
            list.add(new SimpleGrantedAuthority("ROLE_ADMIN"));
        } else if (UserEntity.ROLE_OPERATOR.equals(r)) {
            list.add(new SimpleGrantedAuthority("ROLE_OPERATOR"));
        } else {
            // EDITOR 或未知角色：最小后台权限
            list.add(new SimpleGrantedAuthority("ROLE_EDITOR"));
        }
        return list;
    }
}
