package com.digitalhuman.controller;

import com.digitalhuman.dto.DigitalScriptDto;
import com.digitalhuman.service.DigitalScriptService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api/digital-scripts")
public class DigitalScriptController {

    private final DigitalScriptService digitalScriptService;

    public DigitalScriptController(DigitalScriptService digitalScriptService) {
        this.digitalScriptService = digitalScriptService;
    }

    @GetMapping
    public ResponseEntity<List<DigitalScriptDto>> getScripts(@RequestParam("courseId") UUID courseId) {
        return ResponseEntity.ok(digitalScriptService.getScriptsByCourse(courseId));
    }

    @PostMapping
    public ResponseEntity<List<DigitalScriptDto>> replaceScripts(
            @RequestParam("courseId") UUID courseId,
            @RequestBody @Valid List<DigitalScriptRequest> scripts) {
        List<DigitalScriptDto> payload = scripts.stream()
                .map(item -> DigitalScriptDto.builder()
                        .courseId(courseId)
                        .timestamp(item.getTimestamp())
                        .message(item.getMessage())
                        .speaker(item.getSpeaker())
                        .source(item.getSource())
                        .build())
                .collect(java.util.stream.Collectors.toList());
        return ResponseEntity.ok(digitalScriptService.upsertScripts(courseId, payload));
    }

    public static class DigitalScriptRequest {
        @NotNull
        private Double timestamp;
        @NotNull
        private String message;
        private String speaker;
        private String source;

        public Double getTimestamp() {
            return timestamp;
        }

        public void setTimestamp(Double timestamp) {
            this.timestamp = timestamp;
        }

        public String getMessage() {
            return message;
        }

        public void setMessage(String message) {
            this.message = message;
        }

        public String getSpeaker() {
            return speaker;
        }

        public void setSpeaker(String speaker) {
            this.speaker = speaker;
        }

        public String getSource() {
            return source;
        }

        public void setSource(String source) {
            this.source = source;
        }
    }
}

