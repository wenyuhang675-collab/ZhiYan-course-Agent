package com.digitalhuman.controller;

import com.digitalhuman.dto.JoinCourseRequest;
import com.digitalhuman.dto.LearningSummaryDto;
import com.digitalhuman.dto.ProgressUpdateRequest;
import com.digitalhuman.model.UserEntity;
import com.digitalhuman.repository.UserRepository;
import com.digitalhuman.service.LearningService;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api/learning")
public class LearningController {

    private final LearningService learningService;
    private final UserRepository userRepository;

    public LearningController(LearningService learningService, UserRepository userRepository) {
        this.learningService = learningService;
        this.userRepository = userRepository;
    }

    @PostMapping
    public ResponseEntity<Void> joinCourse(@AuthenticationPrincipal UserDetails userDetails,
                                           @Valid @RequestBody JoinCourseRequest request) {
        UserEntity user = userRepository.findByEmail(userDetails.getUsername())
                .orElseThrow(() -> new IllegalArgumentException("用户不存在"));
        learningService.joinCourse(user, request);
        return ResponseEntity.ok().build();
    }

    @GetMapping
    public ResponseEntity<List<LearningSummaryDto>> listLearning(@AuthenticationPrincipal UserDetails userDetails) {
        UserEntity user = userRepository.findByEmail(userDetails.getUsername())
                .orElseThrow(() -> new IllegalArgumentException("用户不存在"));
        return ResponseEntity.ok(learningService.getLearningCourses(user));
    }

    @PostMapping("/{courseId}/progress")
    public ResponseEntity<Void> updateProgress(@AuthenticationPrincipal UserDetails userDetails,
                                               @PathVariable UUID courseId,
                                               @Valid @RequestBody ProgressUpdateRequest request) {
        UserEntity user = userRepository.findByEmail(userDetails.getUsername())
                .orElseThrow(() -> new IllegalArgumentException("用户不存在"));
        learningService.updateProgress(user, courseId, request);
        return ResponseEntity.ok().build();
    }
}

