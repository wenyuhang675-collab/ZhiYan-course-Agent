package com.digitalhuman.dto;

import lombok.Builder;
import lombok.Data;

import java.util.UUID;

@Data
@Builder
public class LearningSummaryDto {
    private UUID courseId;
    private double progress;
    private UUID lastSectionId;
}

