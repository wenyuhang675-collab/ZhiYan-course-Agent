package com.digitalhuman.dto;

import jakarta.validation.constraints.NotNull;
import lombok.Data;

import java.util.UUID;

@Data
public class JoinCourseRequest {
    @NotNull
    private UUID courseId;
}

