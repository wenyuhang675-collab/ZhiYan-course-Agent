package com.digitalhuman.config;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 知言知识服务的连接配置。
 *
 * <p>关于课程 id：知识服务的知识库 key **直接使用平台课程 UUID**，
 * 因此 {@link #toSlug(String)} 默认是恒等映射（UUID 原样返回）。
 * 早期版本曾用语义化 slug（deadlock / producer-consumer）做 key，
 * 需要靠 application.yml 手工维护映射表；现在只在需要兼容旧数据时才查表。
 */
@Component
@ConfigurationProperties(prefix = "zhiyan")
public class ZhiyanProperties {

    /** 知识服务基础地址，如 http://127.0.0.1:8000 */
    private String baseUrl = "http://127.0.0.1:8000";

    /** 单次请求超时（秒） */
    private int timeoutSeconds = 120;

    /** 旧版 slug 映射（slug -> 本地课程 UUID）。新课程无需维护此项。 */
    private Map<String, String> courses = new LinkedHashMap<>();

    public String getBaseUrl() {
        return baseUrl;
    }

    public void setBaseUrl(String baseUrl) {
        this.baseUrl = baseUrl;
    }

    public int getTimeoutSeconds() {
        return timeoutSeconds;
    }

    public void setTimeoutSeconds(int timeoutSeconds) {
        this.timeoutSeconds = timeoutSeconds;
    }

    public Map<String, String> getCourses() {
        return courses;
    }

    public void setCourses(Map<String, String> courses) {
        this.courses = courses == null ? new LinkedHashMap<>() : courses;
    }

    /**
     * 本地课程 id -> 知识库 key。
     *
     * <p>新设计下知识库 key 就是平台课程 UUID，所以直接返回原值；
     * 只有旧版 yml 里登记了 slug 映射的课程才转成 slug（向后兼容）。
     */
    public String toSlug(String localCourseId) {
        if (localCourseId == null || localCourseId.isBlank()) {
            return null;
        }
        for (Map.Entry<String, String> e : courses.entrySet()) {
            if (localCourseId.equalsIgnoreCase(e.getValue())) {
                return e.getKey();
            }
        }
        // 没有历史映射 → 知识库 key 就是 UUID 本身
        return localCourseId;
    }

    /** 知识库 key -> 本地课程 UUID（旧版 slug 兼容用）。 */
    public String toLocalCourseId(String slug) {
        if (slug == null) {
            return null;
        }
        String mapped = courses.get(slug);
        return mapped != null ? mapped : slug;
    }
}
