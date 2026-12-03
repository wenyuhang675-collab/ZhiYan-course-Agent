package com.digitalhuman.service;

import com.digitalhuman.config.ZhiyanProperties;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 知识服务（知言 Agent）客户端。
 *
 * <p>职责边界：本类只做 HTTP 转发与课程 id 映射，**不含任何 AI 逻辑**。
 * 检索、节点上下文注入、LangGraph 编排全部在 Python 服务里，
 * Java 侧不做二次实现，避免两套逻辑漂移。
 */
@Service
public class ZhiyanService {

    private static final Logger log = LoggerFactory.getLogger(ZhiyanService.class);

    private final ZhiyanProperties props;
    private final ObjectMapper objectMapper;
    private final HttpClient httpClient;

    public ZhiyanService(ZhiyanProperties props, ObjectMapper objectMapper) {
        this.props = props;
        this.objectMapper = objectMapper;
        this.httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                // 必须锁 HTTP/1.1：默认会尝试 h2c 升级，uvicorn(h11) 协商后请求体会丢失，
                // 表现为上游返回 422 "body: Field required"。
                .version(HttpClient.Version.HTTP_1_1)
                .build();
    }

    public boolean isAvailable() {
        try {
            HttpRequest req = HttpRequest.newBuilder(URI.create(props.getBaseUrl() + "/api/health"))
                    .timeout(Duration.ofSeconds(3))
                    .GET()
                    .build();
            HttpResponse<String> resp = httpClient.send(req, HttpResponse.BodyHandlers.ofString());
            return resp.statusCode() == 200;
        } catch (Exception e) {
            log.debug("知识服务不可用: {}", e.getMessage());
            return false;
        }
    }

    /** GET 转发，返回解析后的 JSON。 */
    public JsonNode get(String path, Map<String, String> query) throws Exception {
        return get(path, query, null);
    }

    /** GET 转发（带用户身份）。 */
    public JsonNode get(String path, Map<String, String> query, String userId) throws Exception {
        StringBuilder url = new StringBuilder(props.getBaseUrl()).append(path);
        if (query != null && !query.isEmpty()) {
            url.append('?');
            boolean first = true;
            for (Map.Entry<String, String> e : query.entrySet()) {
                if (e.getValue() == null) {
                    continue;
                }
                if (!first) {
                    url.append('&');
                }
                url.append(java.net.URLEncoder.encode(e.getKey(), StandardCharsets.UTF_8))
                   .append('=')
                   .append(java.net.URLEncoder.encode(e.getValue(), StandardCharsets.UTF_8));
                first = false;
            }
        }
        HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create(url.toString()))
                .timeout(Duration.ofSeconds(props.getTimeoutSeconds()))
                .GET();
        if (userId != null && !userId.isBlank()) {
            builder.header("X-User-Id", userId);
        }
        HttpRequest req = builder.build();
        HttpResponse<String> resp = httpClient.send(req, HttpResponse.BodyHandlers.ofString());
        if (resp.statusCode() >= 400) {
            throw new IllegalStateException("知识服务返回 " + resp.statusCode() + ": " + resp.body());
        }
        return objectMapper.readTree(resp.body());
    }

    /** POST JSON 转发。 */
    public JsonNode post(String path, Object body) throws Exception {
        return post(path, body, null);
    }

    /** POST JSON 转发（带用户身份）。 */
    public JsonNode post(String path, Object body, String userId) throws Exception {
        String json = objectMapper.writeValueAsString(body);
        HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create(props.getBaseUrl() + path))
                .timeout(Duration.ofSeconds(props.getTimeoutSeconds()))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8));
        if (userId != null && !userId.isBlank()) {
            builder.header("X-User-Id", userId);
        }
        HttpRequest req = builder.build();
        HttpResponse<String> resp = httpClient.send(req, HttpResponse.BodyHandlers.ofString());
        if (resp.statusCode() >= 400) {
            throw new IllegalStateException("知识服务返回 " + resp.statusCode() + ": " + resp.body());
        }
        return objectMapper.readTree(resp.body());
    }

    /**
     * PATCH 转发（部分更新）。
     *
     * <p>用于知识点人工校对 —— 只传要改的字段，未传的保持不变。
     * 用 PATCH 而不是 PUT，是因为 PUT 语义是「整体替换」，
     * 前端只想改一个标题时不该把其他字段也重发一遍。
     */
    public JsonNode patch(String path, Object body, String userId) throws Exception {
        String json = objectMapper.writeValueAsString(body);
        HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create(props.getBaseUrl() + path))
                .timeout(Duration.ofSeconds(props.getTimeoutSeconds()))
                .header("Content-Type", "application/json")
                .method("PATCH", HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8));
        if (userId != null && !userId.isBlank()) {
            builder.header("X-User-Id", userId);
        }
        HttpRequest req = builder.build();
        HttpResponse<String> resp = httpClient.send(req, HttpResponse.BodyHandlers.ofString());
        if (resp.statusCode() >= 400) {
            throw new IllegalStateException("知识服务返回 " + resp.statusCode() + ": " + resp.body());
        }
        return objectMapper.readTree(resp.body());
    }

    /** DELETE 转发。 */
    public JsonNode delete(String path) throws Exception {
        return delete(path, null);
    }

    /** DELETE 转发（带用户身份）。 */
    public JsonNode delete(String path, String userId) throws Exception {
        HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create(props.getBaseUrl() + path))
                .timeout(Duration.ofSeconds(props.getTimeoutSeconds()))
                .DELETE();
        if (userId != null && !userId.isBlank()) {
            builder.header("X-User-Id", userId);
        }
        HttpRequest req = builder.build();
        HttpResponse<String> resp = httpClient.send(req, HttpResponse.BodyHandlers.ofString());
        if (resp.statusCode() >= 400) {
            throw new IllegalStateException("知识服务返回 " + resp.statusCode() + ": " + resp.body());
        }
        return objectMapper.readTree(resp.body());
    }

    /**
     * SSE 流式转发：把知识服务的 text/event-stream 原样逐块写到响应输出流。
     *
     * <p>关键点：每读到一块就 flush，否则会被 Servlet 缓冲，前端就看不到「逐字输出」。
     */
    /**
     * 通用 SSE 透传：把任意知识服务端点的事件流原样转发。
     * 用于总智能体（/api/chat/stream），课程旁听用 streamChat（需要包一层 slug 路由）。
     */
    public void streamRaw(String path, Map<String, Object> body, OutputStream out, String userId)
            throws Exception {
        String json = objectMapper.writeValueAsString(body);
        String url = props.getBaseUrl() + path;
        log.info("[Zhiyan] 转发 SSE url={} payload={} userId={}", url, json, userId);

        HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofSeconds(props.getTimeoutSeconds()))
                .header("Content-Type", "application/json")
                .header("Accept", "text/event-stream")
                .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8));
        if (userId != null && !userId.isBlank()) {
            builder.header("X-User-Id", userId);
        }
        HttpRequest req = builder.build();

        HttpResponse<InputStream> resp = httpClient.send(req, HttpResponse.BodyHandlers.ofInputStream());
        if (resp.statusCode() >= 400) {
            String err = new String(resp.body().readAllBytes(), StandardCharsets.UTF_8);
            log.warn("知识服务 SSE 请求失败 {}: {}", resp.statusCode(), err);
            out.write(("event: error\ndata: {\"code\":\"upstream_error\",\"message\":"
                    + objectMapper.writeValueAsString("知识服务返回 " + resp.statusCode())
                    + "}\n\n").getBytes(StandardCharsets.UTF_8));
            out.flush();
            return;
        }

        try (InputStream in = resp.body()) {
            byte[] buf = new byte[2048];
            int n;
            while ((n = in.read(buf)) != -1) {
                out.write(buf, 0, n);
                out.flush();
            }
        }
    }
    public void streamChat(String slug, Map<String, Object> body, OutputStream out, String userId)
            throws Exception {
        String json = objectMapper.writeValueAsString(body);
        String url = props.getBaseUrl() + "/api/courses/" + slug + "/chat/stream";
        log.info("[Zhiyan] 转发流式请求 url={} payload={} userId={}", url, json, userId);
        HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofSeconds(props.getTimeoutSeconds()))
                .header("Content-Type", "application/json")
                .header("Accept", "text/event-stream")
                .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8));
        if (userId != null && !userId.isBlank()) {
            builder.header("X-User-Id", userId);
        }
        HttpRequest req = builder.build();

        HttpResponse<InputStream> resp = httpClient.send(req, HttpResponse.BodyHandlers.ofInputStream());
        if (resp.statusCode() >= 400) {
            String err = new String(resp.body().readAllBytes(), StandardCharsets.UTF_8);
            log.warn("知识服务流式请求失败 {}: {}", resp.statusCode(), err);
            out.write(("event: error\ndata: {\"code\":\"upstream_error\",\"message\":"
                    + objectMapper.writeValueAsString("知识服务返回 " + resp.statusCode())
                    + "}\n\n").getBytes(StandardCharsets.UTF_8));
            out.flush();
            return;
        }

        try (InputStream in = resp.body()) {
            byte[] buf = new byte[2048];
            int n;
            while ((n = in.read(buf)) != -1) {
                out.write(buf, 0, n);
                out.flush();
            }
        }
    }

    /** 把前端的 snake_case / camelCase 入参统一成知识服务要求的 snake_case。 */
    public Map<String, Object> buildChatPayload(String message, Object seconds, String sessionId) {
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("message", message);
        payload.put("seconds", seconds == null ? 0 : seconds);
        if (sessionId != null && !sessionId.isBlank()) {
            payload.put("session_id", sessionId);
        }
        return payload;
    }

    public ZhiyanProperties getProps() {
        return props;
    }
}
