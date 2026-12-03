package com.digitalhuman.dto;

import lombok.Builder;
import lombok.Data;

import java.util.UUID;

@Data
@Builder
public class SectionDto {
    private UUID id;
    private String title;
    private String videoUrl;
    private double duration;
    private int orderIndex;
}

