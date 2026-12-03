package com.digitalhuman.dto.admin;

import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.Data;

import java.time.OffsetDateTime;

/**
 * 大课程（分类）DTO。
 *
 * <p>注意：全局 Jackson 配的是 {@code SNAKE_CASE}，所以 JSON 里字段实际是
 * {@code course_count / sort_order / cover_url}。这里额外用 {@code @JsonProperty}
 * 显式声明，保证序列化名字稳定，不依赖全局配置的隐式转换。
 */
@Data
public class CourseGroupDto {

    private String id;
    private String title;
    private String description;

    @JsonProperty("cover_url")
    private String coverUrl;

    @JsonProperty("sort_order")
    private Integer sortOrder;

    @JsonProperty("created_at")
    private OffsetDateTime createdAt;

    @JsonProperty("updated_at")
    private OffsetDateTime updatedAt;

    /** 子课程数量（列表页展示用） */
    @JsonProperty("course_count")
    private Long courseCount;

    /** 该大课程下所有课程的知识点总数 */
    @JsonProperty("node_count")
    private Long nodeCount;
}
