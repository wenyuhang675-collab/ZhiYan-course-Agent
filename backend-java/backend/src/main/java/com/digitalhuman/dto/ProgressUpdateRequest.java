package com.digitalhuman.dto;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import lombok.Data;

import java.util.UUID;

@Data
public class ProgressUpdateRequest {
    @NotNull
    private UUID sectionId;

    @Min(0)
    @Max(1)
    private double progress;
}

