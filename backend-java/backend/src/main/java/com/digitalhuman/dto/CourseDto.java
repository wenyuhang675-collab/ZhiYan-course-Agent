package com.digitalhuman.dto;

import lombok.Builder;
import lombok.Data;

import java.util.List;
import java.util.UUID;

@Data
@Builder
public class CourseDto {
    private UUID id;
    private String title;
    private String description;
    private String coverUrl;
    private String category;
    private String level;
    private String teacher;
    private List<SectionDto> sections;
}

