package com.digitalhuman.dto;

import lombok.Builder;
import lombok.Data;

import java.util.UUID;

@Data
@Builder
public class DigitalScriptDto {
    private UUID id;
    private UUID courseId;
    private double timestamp;
    private String message;
    private String speaker;
    private String source;
}

