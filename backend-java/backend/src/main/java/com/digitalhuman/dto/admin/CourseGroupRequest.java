package com.digitalhuman.dto.admin;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.Data;

/** 新建/编辑大课程请求。 */
@Data
public class CourseGroupRequest {

    @NotBlank(message = "标题不能为空")
    @Size(max = 255, message = "标题最长 255 字")
    private String title;

    @Size(max = 2000, message = "描述最长 2000 字")
    private String description;

    private String coverUrl;

    private Integer sortOrder;
}
