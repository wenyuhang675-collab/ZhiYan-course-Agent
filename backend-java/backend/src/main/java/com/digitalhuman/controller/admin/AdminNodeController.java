package com.digitalhuman.controller.admin;

import com.digitalhuman.exception.BusinessException;
import com.digitalhuman.service.ZhiyanService;
import com.fasterxml.jackson.databind.JsonNode;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.HashMap;
import java.util.Map;

/**
 * 后台：知识点查看与校对。
 *
 * <p>知识点存在 Python 侧（SQLite），这里只做代理读取。
 * 为什么不缓存到 MySQL：知识点是解析产物，会随重解析整体替换，
 * 在 Java 侧再存一份必然漂移。
 */
@Slf4j
@RestController
@RequestMapping("/api/admin")
public class AdminNodeController {

    private final ZhiyanService zhiyan;

    public AdminNodeController(ZhiyanService zhiyan) {
        this.zhiyan = zhiyan;
    }

    /**
     * 课程的知识点列表（含图示关系）。
     *
     * <p>前端后台详情页用它展示「解析出了什么」，管理员据此判断是否需要重解析。
     */
    @GetMapping("/courses/{courseId}/nodes")
    public ResponseEntity<Map<String, Object>> listNodes(@PathVariable String courseId) {
        try {
            JsonNode data = zhiyan.get("/api/courses/" + courseId + "/nodes", Map.of());
            return ResponseEntity.ok(toMap(data));
        } catch (Exception exc) {
            // 课程还没解析过时 Python 返回 404，这里转成空列表而不是报错，
            // 让后台页面能正常显示「暂无知识点」
            if (String.valueOf(exc.getMessage()).contains("404")) {
                Map<String, Object> empty = new HashMap<>();
                empty.put("course_id", courseId);
                empty.put("node_count", 0);
                empty.put("nodes", java.util.List.of());
                return ResponseEntity.ok(empty);
            }
            log.warn("查询知识点失败 course={} : {}", courseId, exc.getMessage());
            throw new BusinessException(502, "查询知识点失败：" + brief(exc));
        }
    }

    /** 单个知识点的完整内容（含 summary / key_points / terms / 图示）。 */
    @GetMapping("/courses/{courseId}/nodes/{nodeIndex}")
    public ResponseEntity<Map<String, Object>> getNode(@PathVariable String courseId,
                                                       @PathVariable int nodeIndex) {
        try {
            JsonNode data = zhiyan.get(
                    "/api/courses/" + courseId + "/nodes/" + nodeIndex, Map.of());
            return ResponseEntity.ok(toMap(data));
        } catch (Exception exc) {
            throw new BusinessException(502, "查询知识点失败：" + brief(exc));
        }
    }

    /** 代理任意资产状态（前端轮询用，避免直接暴露 Python 端口）。 */
    // 注意：该路由已在 AdminUploadController 中定义，这里不再重复注册。

    @SuppressWarnings("unchecked")
    private Map<String, Object> toMap(JsonNode node) {
        return new com.fasterxml.jackson.databind.ObjectMapper().convertValue(node, Map.class);
    }

    private static String brief(Exception exc) {
        String m = exc.getMessage();
        if (m == null) {
            return exc.getClass().getSimpleName();
        }
        return m.length() > 180 ? m.substring(0, 180) + "…" : m;
    }
}
