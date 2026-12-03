package com.digitalhuman.config;

import com.digitalhuman.security.JwtAuthenticationFilter;
import com.digitalhuman.service.UserDetailsServiceImpl;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.authentication.dao.DaoAuthenticationProvider;
import org.springframework.security.config.annotation.authentication.configuration.AuthenticationConfiguration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

/**
 * 安全配置。
 *
 * <p>角色模型（2026-12-03 新增）：
 * <ul>
 *   <li>{@code ADMIN} —— 全部权限（含用户管理）</li>
 *   <li>{@code OPERATOR} —— 审核上传内容、触发解析</li>
 *   <li>{@code EDITOR} —— 上传视频、编辑课程信息</li>
 * </ul>
 *
 * <p>注意 {@code UserDetailsServiceImpl} 给 ADMIN 同时授予了
 * ROLE_OPERATOR 和 ROLE_EDITOR，所以这里不必到处写 hasAnyRole。
 */
@Configuration
@EnableMethodSecurity
public class SecurityConfig {

    private final JwtAuthenticationFilter jwtAuthenticationFilter;
    private final UserDetailsServiceImpl userDetailsService;

    public SecurityConfig(JwtAuthenticationFilter jwtAuthenticationFilter,
                          UserDetailsServiceImpl userDetailsService) {
        this.jwtAuthenticationFilter = jwtAuthenticationFilter;
        this.userDetailsService = userDetailsService;
    }

    @Bean
    public SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
                .csrf(csrf -> csrf.disable())
                .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(auth -> auth
                        // ---------------- 公开 ----------------
                        .requestMatchers(HttpMethod.POST, "/api/auth/**").permitAll()
                        .requestMatchers(HttpMethod.GET, "/api/courses", "/api/courses/**").permitAll()
                        .requestMatchers(HttpMethod.GET, "/api/digital-scripts", "/api/digital-scripts/**").permitAll()
                        .requestMatchers(HttpMethod.POST, "/api/chat/**").permitAll()
                        .requestMatchers("/api/ai/**").permitAll()
                        .requestMatchers(HttpMethod.GET, "/videos/**").permitAll()
                        .requestMatchers(HttpMethod.HEAD, "/videos/**").permitAll()
                        .requestMatchers("/swagger-ui/**", "/v3/api-docs/**").permitAll()

                        // ---------------- 后台：仅管理员 ----------------
                        // 用户与角色管理是最高危操作，只有管理员能碰
                        .requestMatchers("/api/admin/users/**").hasRole("ADMIN")
                        // 资产清理是破坏性操作（删磁盘文件），只有管理员能碰
                        .requestMatchers("/api/admin/assets/**").hasRole("ADMIN")
                        // 大课程的增删改会改变整个内容结构
                        .requestMatchers(HttpMethod.POST, "/api/admin/groups/**").hasRole("ADMIN")
                        .requestMatchers(HttpMethod.PUT, "/api/admin/groups/**").hasRole("ADMIN")
                        .requestMatchers(HttpMethod.DELETE, "/api/admin/groups/**").hasRole("ADMIN")
                        // 删除课程会连带删掉知识点，只有管理员能做
                        .requestMatchers(HttpMethod.DELETE, "/api/admin/courses/**").hasRole("ADMIN")

                        // ---------------- 后台：运营 ----------------
                        // 审核与解析是运营职责
                        .requestMatchers("/api/admin/review/**").hasRole("OPERATOR")
                        .requestMatchers(HttpMethod.POST, "/api/admin/courses/*/parse")
                        .hasRole("OPERATOR")
                        .requestMatchers(HttpMethod.POST, "/api/admin/jobs/*/cancel")
                        .hasRole("OPERATOR")
                        // 知识点校对：运营能改（看到识别错字直接修，不用重解析）
                        .requestMatchers(HttpMethod.PATCH, "/api/admin/courses/*/nodes/*")
                        .hasRole("OPERATOR")

                        // ---------------- 后台：三种角色都可 ----------------
                        .requestMatchers("/api/admin/**")
                        .hasAnyRole("ADMIN", "OPERATOR", "EDITOR")

                        .anyRequest().authenticated()
                )
                .authenticationProvider(authenticationProvider(userDetailsService))
                .addFilterBefore(jwtAuthenticationFilter, UsernamePasswordAuthenticationFilter.class)
                // 区分 401 与 403：
                //   401 —— 没登录 / token 失效，前端跳登录页
                //   403 —— 已登录但角色不够，前端提示无权限
                .exceptionHandling(ex -> ex
                        .authenticationEntryPoint((request, response, authException) -> {
                            response.setStatus(401);
                            response.setContentType("application/json;charset=UTF-8");
                            response.getWriter().write(
                                    "{\"code\":401,\"message\":\"未登录或登录已过期，请重新登录\"}");
                        })
                        .accessDeniedHandler((request, response, deniedException) -> {
                            response.setStatus(403);
                            response.setContentType("application/json;charset=UTF-8");
                            response.getWriter().write(
                                    "{\"code\":403,\"message\":\"没有权限执行该操作（当前角色权限不足）\"}");
                        })
                );
        return http.build();
    }

    @Bean
    public AuthenticationProvider authenticationProvider(UserDetailsServiceImpl userDetailsService) {
        DaoAuthenticationProvider provider = new DaoAuthenticationProvider();
        provider.setUserDetailsService(userDetailsService);
        provider.setPasswordEncoder(passwordEncoder());
        return provider;
    }

    @Bean
    public PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    public AuthenticationManager authenticationManager(AuthenticationConfiguration configuration) throws Exception {
        return configuration.getAuthenticationManager();
    }
}
