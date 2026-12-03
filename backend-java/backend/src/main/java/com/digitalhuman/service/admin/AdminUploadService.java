package com.digitalhuman.service.admin;

import com.digitalhuman.config.ZhiyanProperties;
import com.digitalhuman.exception.BusinessException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.*;
import org.springframework.stereotype.Service;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.security.MessageDigest;
import java.util.Map;

/**
 * 上传服务：把视频从 Java 转发到 Python 的 {@code POST /api/assets/upload}。
 *
 * <p><b>为什么用 RestTemplate 而不是 HttpClient</b>：multipart 编码手写容易出错
 * （boundary、filename 转义、中文文件名），Spring 的
 * {@code MultiValueMap + ByteArrayResource} 更稳。
 *
 * <p><b>为什么用专门的 uploadRestTemplate</b>：默认 RestTemplate 读超时只有 30 秒，
 * 上传 100MB 视频经代理转发生效前就会超时。上传专用实例给到 10 分钟。
 *
 * <p><b>为什么先读进内存</b>：multipart 编码需要知道内容长度，
 * 而 {@code MultipartFile#getInputStream()} 不能重复读。
 * 限制 105MB，内存可承受；若将来放宽需改成流式分段。
 */
@Slf4j
@Service
public class AdminUploadService {

    private final ZhiyanProperties props;
    private final ObjectMapper objectMapper;
    private final RestTemplate uploadRestTemplate;

    public AdminUploadService(ZhiyanProperties props,
                              ObjectMapper objectMapper,
                              @Qualifier("uploadRestTemplate") RestTemplate uploadRestTemplate) {
        this.props = props;
        this.objectMapper = objectMapper;
        this.uploadRestTemplate = uploadRestTemplate;
    }

    /**
     * 转发上传到 Python。
     *
     * @param autoAnalyze true 时 Python 侧上传完即触发解析（本项目的默认策略是 false，
     *                    由后台手动点「开始解析」，便于展示预估成本）
     * @return Python 返回的 JSON（含 asset_id / size / upload_sec 等）
     */
    public Map<String, Object> uploadToPython(MultipartFile file, String courseId,
                                              boolean autoAnalyze) {
        String base = props.getBaseUrl();
        String url = base + "/api/assets/upload";

        byte[] bytes;
        try {
            bytes = file.getBytes();
        } catch (IOException exc) {
            throw new BusinessException(500, "读取上传文件失败：" + exc.getMessage());
        }

        MultiValueMap<String, Object> parts = new LinkedMultiValueMap<>();
        ByteArrayResource resource = new ByteArrayResource(bytes) {
            @Override
            public String getFilename() {
                // 必须重写：默认返回 null 会让 Python 侧收到空的 filename
                String n = file.getOriginalFilename();
                return (n == null || n.isBlank()) ? "video.mp4" : n;
            }
        };
        parts.add("file", resource);
        parts.add("course_id", courseId);
        parts.add("title", "");
        parts.add("user_id", "admin");
        parts.add("auto_analyze", String.valueOf(autoAnalyze));

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.MULTIPART_FORM_DATA);
        HttpEntity<MultiValueMap<String, Object>> entity = new HttpEntity<>(parts, headers);

        long t0 = System.currentTimeMillis();
        try {
            ResponseEntity<String> resp =
                    uploadRestTemplate.postForEntity(url, entity, String.class);
            long ms = System.currentTimeMillis() - t0;
            log.info("转发上传成功 course={} size={}MB 耗时={}ms",
                    courseId, bytes.length / 1024 / 1024, ms);

            if (!resp.getStatusCode().is2xxSuccessful() || resp.getBody() == null) {
                throw new BusinessException(502,
                        "Python 返回异常状态：" + resp.getStatusCode());
            }
            JsonNode node = objectMapper.readTree(resp.getBody());
            @SuppressWarnings("unchecked")
            Map<String, Object> map = objectMapper.convertValue(node, Map.class);
            map.putIfAbsent("upload_sec", ms / 1000.0);
            return map;
        } catch (RestClientException exc) {
            log.error("转发上传失败 course={}", courseId, exc);
            throw new BusinessException(502,
                    "上传到 AI 服务失败（" + base + "）：" + brief(exc));
        } catch (IOException exc) {
            throw new BusinessException(500, "解析 Python 响应失败：" + exc.getMessage());
        }
    }

    /** 查资产状态（代理 Python）。 */
    public Map<String, Object> statusOf(String assetId) {
        String url = props.getBaseUrl() + "/api/assets/" + assetId + "/status";
        try {
            String body = uploadRestTemplate.getForObject(url, String.class);
            if (body == null) {
                throw new BusinessException(502, "Python 返回空响应");
            }
            JsonNode node = objectMapper.readTree(body);
            @SuppressWarnings("unchecked")
            Map<String, Object> map = objectMapper.convertValue(node, Map.class);
            return map;
        } catch (RestClientException exc) {
            throw new BusinessException(502, "查询资产状态失败：" + brief(exc));
        } catch (IOException exc) {
            throw new BusinessException(500, "解析响应失败：" + exc.getMessage());
        }
    }

    /** 计算文件 sha256，用于「同一视频已解析过」检查。 */
    public String sha256Of(MultipartFile file) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] digest = md.digest(file.getBytes());
            StringBuilder sb = new StringBuilder(64);
            for (byte b : digest) {
                sb.append(String.format("%02x", b));
            }
            return sb.toString();
        } catch (Exception exc) {
            log.warn("计算 sha256 失败: {}", exc.getMessage());
            return null;
        }
    }

    private static String brief(Exception exc) {
        String m = exc.getMessage();
        if (m == null) {
            return exc.getClass().getSimpleName();
        }
        return m.length() > 180 ? m.substring(0, 180) + "…" : m;
    }
}
