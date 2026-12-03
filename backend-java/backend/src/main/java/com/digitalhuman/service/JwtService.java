package com.digitalhuman.service;

import io.jsonwebtoken.Claims;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.SignatureAlgorithm;
import io.jsonwebtoken.io.Decoders;
import io.jsonwebtoken.security.Keys;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.stereotype.Service;

import java.security.Key;
import java.time.Instant;
import java.util.Collections;
import java.util.Date;
import java.util.HashMap;
import java.util.Map;

/**
 * JWT 签发与解析。
 *
 * <p>token 里带两个业务 claim：
 * <ul>
 *   <li>{@code uid} —— 用户 id（多用户隔离用，Python 侧按它存笔记/画像）</li>
 *   <li>{@code role} —— 角色（**仅供前端展示菜单**，不作为鉴权依据）</li>
 * </ul>
 *
 * <p><b>为什么角色不作为鉴权依据</b>：token 有效期 7 天，改角色后旧 token
 * 仍带旧角色。鉴权一律走 {@code UserDetailsServiceImpl} 实时查库，
 * 保证改角色立即生效。
 */
@Service
public class JwtService {

    @Value("${security.jwt.secret}")
    private String jwtSecret;

    @Value("${security.jwt.expiration}")
    private long jwtExpiration;

    public String generateToken(UserDetails userDetails) {
        return generateToken(Collections.emptyMap(), userDetails);
    }

    /** 生成带 userId claim 的 token（多用户隔离需要）。 */
    public String generateToken(UserDetails userDetails, String userId) {
        return generateToken(userDetails, userId, null);
    }

    /** 生成带 userId 与 role 的 token。role 仅用于前端展示。 */
    public String generateToken(UserDetails userDetails, String userId, String role) {
        Map<String, Object> claims = new HashMap<>();
        if (userId != null) {
            claims.put("uid", userId);
        }
        if (role != null) {
            claims.put("role", role);
        }
        return generateToken(claims, userDetails);
    }

    /** 从 token 里取 userId（旧 token 没这个 claim 时返回 null）。 */
    public String extractUserId(String token) {
        Object uid = extractAllClaims(token).get("uid");
        return uid == null ? null : String.valueOf(uid);
    }

    /** 从 token 里取角色（仅展示用，不要拿它做鉴权）。 */
    public String extractRole(String token) {
        Object role = extractAllClaims(token).get("role");
        return role == null ? null : String.valueOf(role);
    }

    public String generateToken(Map<String, Object> extraClaims, UserDetails userDetails) {
        Instant now = Instant.now();
        return Jwts.builder()
                .setClaims(extraClaims)
                .setSubject(userDetails.getUsername())
                .setIssuedAt(Date.from(now))
                .setExpiration(Date.from(now.plusSeconds(jwtExpiration)))
                .signWith(getSigningKey(), SignatureAlgorithm.HS256)
                .compact();
    }

    public boolean isTokenValid(String token, UserDetails userDetails) {
        String username = extractUsername(token);
        return username.equals(userDetails.getUsername()) && !isTokenExpired(token);
    }

    public String extractUsername(String token) {
        return extractAllClaims(token).getSubject();
    }

    private boolean isTokenExpired(String token) {
        return extractAllClaims(token).getExpiration().before(new Date());
    }

    private Claims extractAllClaims(String token) {
        return Jwts.parserBuilder()
                .setSigningKey(getSigningKey())
                .build()
                .parseClaimsJws(token)
                .getBody();
    }

    private Key getSigningKey() {
        byte[] keyBytes = Decoders.BASE64.decode(jwtSecret);
        return Keys.hmacShaKeyFor(keyBytes);
    }
}
