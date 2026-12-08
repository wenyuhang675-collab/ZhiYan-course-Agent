package com.digitalhuman.controller;

import com.digitalhuman.config.ZhiyanProperties;
import com.digitalhuman.security.JwtAuthenticationFilter;
import com.digitalhuman.service.ZhiyanService;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 课程 AI 助手接口：把前端请求转发给知识服务（知言 Agent）。
 *
 * <p>路径参数 {@code courseId} 用的是本项目的课程 UUID，
 * 由 {@link ZhiyanProperties} 映射成知识服务的 slug 后再转发。
 */
@RestController
@RequestMapping("/api/ai")
public class ZhiyanAiController {

    private static final Logger log = LoggerFactory.getLogger(ZhiyanAiController.class);

    private final ZhiyanService zhiyan;
    private final ZhiyanProperties props;
    private final ObjectMapper objectMapper;

    public ZhiyanAiController(ZhiyanService zhiyan, ZhiyanProperties props, ObjectMapper objectMapper) {
        this.zhiyan = zhiyan;
        this.props = props;
        this.objectMapper = objectMapper;
    }

    /** 从 request attribute 取当前用户 id；未登录时返回 null。 */
    private String currentUserId(jakarta.servlet.http.HttpServletRequest request) {
        Object uid = request.getAttribute(JwtAuthenticationFilter.USER_ID_ATTRIBUTE);
        return uid == null ? null : String.valueOf(uid);
    }

    // ---------------------------------------------------------------- 健康检查

    @GetMapping("/health")
    public ResponseEntity<Map<String, Object>> health() {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("zhiyan", zhiyan.isAvailable() ? "up" : "down");
        body.put("base_url", props.getBaseUrl());
        body.put("mapped_courses", props.getCourses().size());
        return ResponseEntity.ok(body);
    }

    // ---------------------------------------------------------------- 课程与节点

    @GetMapping("/courses")
    public ResponseEntity<Map<String, Object>> courses() {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("courses", props.getCourses());
        return ResponseEntity.ok(body);
    }

    @GetMapping("/courses/{courseId}/nodes")
    public ResponseEntity<?> nodes(@PathVariable String courseId) {
        String slug = props.toSlug(courseId);
        if (slug == null) {
            return ResponseEntity.ok(Map.of("course_id", courseId, "nodes", java.util.List.of(),
                    "mapped", false, "message", "该课程尚未接入知识点解析"));
        }
        try {
            JsonNode data = zhiyan.get("/api/courses/" + slug + "/nodes", null);
            Map<String, Object> body = objectMapper.convertValue(data, Map.class);
            body.put("mapped", true);
            body.put("local_course_id", courseId);
            return ResponseEntity.ok(body);
        } catch (Exception e) {
            log.warn("获取知识点失败: {}", e.getMessage());
            return ResponseEntity.ok(Map.of("course_id", courseId, "slug", slug,
                    "nodes", java.util.List.of(), "mapped", true, "error", e.getMessage()));
        }
    }

    @GetMapping("/courses/{courseId}/node-at")
    public ResponseEntity<?> nodeAt(@PathVariable String courseId,
                                    @RequestParam(defaultValue = "0") double seconds) {
        String slug = props.toSlug(courseId);
        if (slug == null) {
            return ResponseEntity.ok(Map.of("seconds", seconds, "node", null, "mapped", false));
        }
        try {
            JsonNode data = zhiyan.get("/api/courses/" + slug + "/node-at",
                    Map.of("seconds", String.valueOf(seconds)));
            return ResponseEntity.ok(objectMapper.convertValue(data, Map.class));
        } catch (Exception e) {
            return ResponseEntity.ok(Map.of("seconds", seconds, "node", null, "error", e.getMessage()));
        }
    }

    // ---------------------------------------------------------------- SSE 对话

    /**
     * 旁听对话（流式）。前端用 fetch 读取 text/event-stream。
     *
     * <p>返回 {@link StreamingResponseBody} 而非 SseEmitter：这里不需要 Spring 帮忙格式化事件，
     * 知识服务吐出来的就是标准 SSE 文本，原样透传最省事也最不容易出错。
     */
    @PostMapping(value = "/courses/{courseId}/chat/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public ResponseEntity<StreamingResponseBody> chatStream(@PathVariable String courseId,
                                                            @RequestBody Map<String, Object> body,
                                                            jakarta.servlet.http.HttpServletRequest request) {
        String userId = currentUserId(request);
        String slug = props.toSlug(courseId);
        if (slug == null) {
            return ResponseEntity.ok(streamOf("event: error\ndata: {\"code\":\"course_not_mapped\","
                    + "\"message\":\"该课程尚未接入知识点解析\"}\n\n"));
        }

        Object message = body.get("message");
        if (message == null || String.valueOf(message).isBlank()) {
            return ResponseEntity.ok(streamOf("event: error\ndata: {\"code\":\"empty_message\","
                    + "\"message\":\"消息不能为空\"}\n\n"));
        }

        String sessionId = body.get("session_id") == null ? null
                : body.get("session_id").toString();

        Map<String, Object> payload = zhiyan.buildChatPayload(
                String.valueOf(message), body.get("seconds"), sessionId);

        StreamingResponseBody stream = out -> {
            try {
                zhiyan.streamChat(slug, payload, out, userId);
            } catch (Exception e) {
                log.warn("流式转发中断: {}", e.getMessage());
                try {
                    String msg = objectMapper.writeValueAsString("知识服务连接失败：" + e.getMessage());
                    out.write(("event: error\ndata: {\"code\":\"upstream_down\",\"message\":"
                            + msg + "}\n\n").getBytes(java.nio.charset.StandardCharsets.UTF_8));
                    out.flush();
                } catch (Exception ignored) {
                    // 连接已断，无处可写
                }
            }
        };

        return ResponseEntity.ok()
                .contentType(MediaType.TEXT_EVENT_STREAM)
                .header("Cache-Control", "no-cache")
                .header("X-Accel-Buffering", "no")
                .header("Connection", "keep-alive")
                .body(stream);
    }

    private StreamingResponseBody streamOf(String text) {
        return out -> {
            out.write(text.getBytes(java.nio.charset.StandardCharsets.UTF_8));
            out.flush();
        };
    }

    // ---------------------------------------------------------------- 总智能体（跨课程）

    @GetMapping("/summary/courses")
    public ResponseEntity<?> summaryCourses() {
        try {
            return ResponseEntity.ok(objectMapper.convertValue(
                    zhiyan.get("/api/chat/courses", null), Map.class));
        } catch (Exception e) {
            return ResponseEntity.ok(Map.of("courses", java.util.List.of(), "error", e.getMessage()));
        }
    }

    @PostMapping("/summary/route")
    public ResponseEntity<?> summaryRoute(@RequestBody Map<String, Object> body,
                                          jakarta.servlet.http.HttpServletRequest request) {
        Object msg = body.get("message");
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("message", msg == null ? "" : msg);
        try {
            return ResponseEntity.ok(objectMapper.convertValue(
                    zhiyan.post("/api/chat/route", payload, currentUserId(request)), Map.class));
        } catch (Exception e) {
            return ResponseEntity.ok(Map.of("target", "summary", "source", "default",
                    "error", e.getMessage()));
        }
    }

    /**
     * 总智能体流式对话（跨课程）。与课程旁听接口的差别：不传 seconds，不做节点定位。
     */
    @PostMapping(value = "/summary/chat/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public ResponseEntity<StreamingResponseBody> summaryChatStream(
            @RequestBody Map<String, Object> body,
            jakarta.servlet.http.HttpServletRequest request) {
        String userId = currentUserId(request);
        Object message = body.get("message");
        if (message == null || String.valueOf(message).isBlank()) {
            return ResponseEntity.ok(streamOf("event: error\ndata: {\"code\":\"empty_message\","
                    + "\"message\":\"消息不能为空\"}\n\n"));
        }

        String sessionId = body.get("session_id") == null ? null : body.get("session_id").toString();
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("message", String.valueOf(message));
        if (sessionId != null && !sessionId.isBlank()) {
            payload.put("session_id", sessionId);
        }

        StreamingResponseBody stream = out -> {
            try {
                zhiyan.streamRaw("/api/chat/stream", payload, out, userId);
            } catch (Exception e) {
                log.warn("总智能体流式转发中断: {}", e.getMessage());
                try {
                    String msg = objectMapper.writeValueAsString("知识服务连接失败：" + e.getMessage());
                    out.write(("event: error\ndata: {\"code\":\"upstream_down\",\"message\":"
                            + msg + "}\n\n").getBytes(java.nio.charset.StandardCharsets.UTF_8));
                    out.flush();
                } catch (Exception ignored) {
                    // 连接已断
                }
            }
        };

        return ResponseEntity.ok()
                .contentType(MediaType.TEXT_EVENT_STREAM)
                .header("Cache-Control", "no-cache")
                .header("X-Accel-Buffering", "no")
                .body(stream);
    }

    // ---------------------------------------------------------------- 练习（判分）

    /**
     * 提交作答，由知识服务判分并回写学习画像（薄弱点 / 最近练习）。
     *
     * <p>Java 侧只做转发：判分规则、简答题的模型评审、画像写入都在 Python 侧。
     */
    @PostMapping("/quiz/submit")
    public ResponseEntity<?> submitQuiz(@RequestBody Map<String, Object> body,
                                        jakarta.servlet.http.HttpServletRequest request) {
        try {
            return ResponseEntity.ok(objectMapper.convertValue(
                    zhiyan.post("/api/quiz/submit", body, currentUserId(request)), Map.class));
        } catch (Exception e) {
            log.warn("练习判分失败: {}", e.getMessage());
            return ResponseEntity.status(502).body(Map.of("error", e.getMessage()));
        }
    }

    /** 练习统计（各章节正确率）。 */
    @GetMapping("/quiz/stats")
    public ResponseEntity<?> quizStats(jakarta.servlet.http.HttpServletRequest request) {
        try {
            return ResponseEntity.ok(objectMapper.convertValue(
                    zhiyan.get("/api/quiz/stats", null, currentUserId(request)), Map.class));
        } catch (Exception e) {
            return ResponseEntity.ok(Map.of("attempts", 0, "avg_score", 0.0, "by_chapter", java.util.List.of()));
        }
    }

    // ---------------------------------------------------------------- 会话（持久记忆）

    /** 列出当前用户的会话（Python 侧已按 X-User-Id 隔离）。 */
    @GetMapping("/sessions")
    public ResponseEntity<?> listSessions(jakarta.servlet.http.HttpServletRequest request) {
        try {
            return ResponseEntity.ok(objectMapper.convertValue(
                    zhiyan.get("/api/sessions", null, currentUserId(request)), Map.class));
        } catch (Exception e) {
            return ResponseEntity.status(502).body(Map.of("sessions", java.util.List.of(), "error", e.getMessage()));
        }
    }

    /** 新建会话；title / course_id 可选。 */
    @PostMapping("/sessions")
    public ResponseEntity<?> createSession(@RequestBody(required = false) Map<String, Object> body,
                                           jakarta.servlet.http.HttpServletRequest request) {
        Map<String, Object> payload = body == null ? new LinkedHashMap<>() : new LinkedHashMap<>(body);
        try {
            return ResponseEntity.ok(objectMapper.convertValue(
                    zhiyan.post("/api/sessions", payload, currentUserId(request)), Map.class));
        } catch (Exception e) {
            return ResponseEntity.status(502).body(Map.of("error", e.getMessage()));
        }
    }

    /** 拉某会话的消息历史。 */
    @GetMapping("/sessions/{sessionId}/messages")
    public ResponseEntity<?> sessionMessages(@PathVariable String sessionId,
                                             jakarta.servlet.http.HttpServletRequest request) {
        try {
            return ResponseEntity.ok(objectMapper.convertValue(
                    zhiyan.get("/api/sessions/" + sessionId + "/messages", null, currentUserId(request)), Map.class));
        } catch (Exception e) {
            return ResponseEntity.status(502).body(Map.of("messages", java.util.List.of(), "error", e.getMessage()));
        }
    }

    /** 删除会话（Python 侧会校验归属，非本人返回 404）。 */
    @DeleteMapping("/sessions/{sessionId}")
    public ResponseEntity<?> deleteSession(@PathVariable String sessionId,
                                           jakarta.servlet.http.HttpServletRequest request) {
        try {
            return ResponseEntity.ok(objectMapper.convertValue(
                    zhiyan.delete("/api/sessions/" + sessionId, currentUserId(request)), Map.class));
        } catch (Exception e) {
            return ResponseEntity.status(502).body(Map.of("error", e.getMessage()));
        }
    }

    // ---------------------------------------------------------------- 笔记

    @GetMapping("/notes")
    public ResponseEntity<?> listNotes(@RequestParam(required = false) String courseId,
                                       @RequestParam(required = false) String keyword,
                                       @RequestParam(defaultValue = "100") int limit,
                                       jakarta.servlet.http.HttpServletRequest request) {
        Map<String, String> q = new LinkedHashMap<>();
        String slug = courseId == null ? null : props.toSlug(courseId);
        // 未映射的课程只能用本地 id 查（知识服务里也存了这个 course_id）
        q.put("course_id", slug != null ? slug : courseId);
        q.put("keyword", keyword == null ? "" : keyword);
        q.put("limit", String.valueOf(limit));
        String uid = currentUserId(request);
        if (uid != null) {
            q.put("user_id", uid);
        }
        try {
            JsonNode data = zhiyan.get("/api/notes", q, uid);
            return ResponseEntity.ok(objectMapper.convertValue(data, Map.class));
        } catch (Exception e) {
            return ResponseEntity.ok(Map.of("total", 0, "notes", java.util.List.of(),
                    "error", e.getMessage()));
        }
    }

    @GetMapping("/notes/stats")
    public ResponseEntity<?> noteStats(jakarta.servlet.http.HttpServletRequest request) {
        try {
            return ResponseEntity.ok(objectMapper.convertValue(
                    zhiyan.get("/api/notes/stats", null, currentUserId(request)), Map.class));
        } catch (Exception e) {
            return ResponseEntity.ok(Map.of("total", 0, "error", e.getMessage()));
        }
    }

    @PostMapping("/notes")
    public ResponseEntity<?> createNote(@RequestBody Map<String, Object> body,
                                       jakarta.servlet.http.HttpServletRequest request) {
        Object courseIdRaw = body.get("course_id");
        if (courseIdRaw == null) {
            courseIdRaw = body.get("courseId");
        }
        String localId = courseIdRaw == null ? null : courseIdRaw.toString();
        String slug = props.toSlug(localId);

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("course_id", slug != null ? slug : localId);
        payload.put("content", body.getOrDefault("content", ""));
        if (body.get("title") != null) {
            payload.put("title", body.get("title"));
        }
        // 节点号与时间锚点：兼容 snake_case / camelCase
        Object nodeIndex = body.get("node_index") != null ? body.get("node_index") : body.get("nodeIndex");
        if (nodeIndex != null) {
            payload.put("node_index", nodeIndex);
        }
        Object anchor = body.get("anchor_seconds") != null ? body.get("anchor_seconds")
                : body.get("anchorSeconds");
        if (anchor != null) {
            payload.put("anchor_seconds", anchor);
        }
        payload.put("source", body.getOrDefault("source", "MANUAL"));
        String uid = currentUserId(request);
        if (uid != null) {
            payload.put("user_id", uid);
        }

        try {
            JsonNode data = zhiyan.post("/api/notes", payload, uid);
            return ResponseEntity.ok(objectMapper.convertValue(data, Map.class));
        } catch (Exception e) {
            log.warn("保存笔记失败: {}", e.getMessage());
            return ResponseEntity.status(502)
                    .body(Map.of("error", "保存笔记失败：" + e.getMessage()));
        }
    }

    @DeleteMapping("/notes/{noteId}")
    public ResponseEntity<?> deleteNote(@PathVariable String noteId,
                                        jakarta.servlet.http.HttpServletRequest request) {
        try {
            String uid = currentUserId(request);
            String path = "/api/notes/" + noteId + (uid == null ? "" : "?user_id=" + uid);
            return ResponseEntity.ok(objectMapper.convertValue(zhiyan.delete(path, uid), Map.class));
        } catch (Exception e) {
            return ResponseEntity.status(502).body(Map.of("error", e.getMessage()));
        }
    }
}
