package com.digitalhuman.dto.admin;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.Data;

/** 新建/编辑课程请求。 */
@Data
public class AdminCourseRequest {

    @NotBlank(message = "标题不能为空")
    @Size(max = 255)
    private String title;

    /** 所属大课程（可空 = 未分类） */
    private String groupId;

    /**
     * 业务标识。留空时自动生成（course-{id 前8位}）。
     * 注意：知识库仍用 course.id，code 只用于 URL 和展示。
     */
    @Size(max = 64)
    private String code;

    @Size(max = 1024)
    private String description;

    private String coverUrl;

    private String category;
    private String level;
    private String teacher;
    private Integer sortOrder;
}
