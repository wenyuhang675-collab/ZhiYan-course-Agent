package com.digitalhuman.controller;

import com.digitalhuman.dto.ChatRequest;
import com.digitalhuman.dto.ChatResponse;
import com.digitalhuman.service.MiniMaxService;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/chat")
public class ChatController {

    private final MiniMaxService miniMaxService;

    public ChatController(MiniMaxService miniMaxService) {
        this.miniMaxService = miniMaxService;
    }

    @PostMapping
    public ResponseEntity<ChatResponse> chat(@RequestBody @Valid ChatRequest request) {
        try {
            String content = miniMaxService.chat(request.getMessages());
            return ResponseEntity.ok(ChatResponse.builder()
                    .content(content)
                    .role("assistant")
                    .success(true)
                    .build());
        } catch (Exception e) {
            return ResponseEntity.ok(ChatResponse.builder()
                    .success(false)
                    .error(e.getMessage())
                    .build());
        }
    }
}
