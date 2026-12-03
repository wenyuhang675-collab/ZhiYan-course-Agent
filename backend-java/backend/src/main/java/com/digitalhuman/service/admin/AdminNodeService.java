package com.digitalhuman.service.admin;

import com.digitalhuman.exception.BusinessException;
import com.digitalhuman.service.ZhiyanService;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 知识点人工校对（ADMIN / OPERATOR）。
 *
 * <p>为什么允许运营改知识点：解析产出的标题和总结难免有偏差
 * （比如把「PCB」识别成「PC B」），运营看到后能直接修，
 * 不用为了一个字重新解析一次（¥0.25）。
 *
 * <p>权限：详见 {@code SecurityConfig}。
 */
@Slf4j
@Service
public class AdminNodeService {

    private final ZhiyanService zhiyan;
    private final ObjectMapper objectMapper;

    public AdminNodeService(ZhiyanService zhiyan, ObjectMapper objectMapper) {
        this.zhiyan = zhiyan;
        this.objectMapper = objectMapper;
    }

    /**
     * 校对单个知识点。
     *
     * <p>只允许改 4 个字段，其他字段（时间轴、terms、narration）传了会被忽略：
     * <ul>
     *   <li>{@code title} —— 标题</li>
     *   <li>{@code summary} —— 总结</li>
     *   <li>{@code key_points} —— 关键点列表</li>
     *   <li>{@code visual_relations} —— 图示关系</li>
     * </ul>
     *
     * @return 更新后的节点
     */
    public Map<String, Object> patchNode(String courseId, int nodeIndex, Map<String, Object> patch) {
        // 只透传白名单字段，防止前端误传 start/end 把时间轴改坏
        Map<String, Object> body = new LinkedHashMap<>();
        for (String key : new String[]{"title", "summary", "key_points", "visual_relations"}) {
            if (patch.containsKey(key) && patch.get(key) != null) {
                body.put(key, patch.get(key));
            }
        }
        if (body.isEmpty()) {
            throw new BusinessException(400,
                    "没有可修改的字段。只支持：title / summary / key_points / visual_relations");
        }

        try {
            JsonNode data = zhiyan.patch(
                    "/api/courses/" + courseId + "/nodes/" + nodeIndex, body, null);
            @SuppressWarnings("unchecked")
            Map<String, Object> result = objectMapper.convertValue(data, Map.class);
            log.info("知识点校对 course={} node={} fields={}",
                    courseId, nodeIndex, body.keySet());
            return result;
        } catch (Exception exc) {
            throw new BusinessException(502, "校对知识点失败：" + brief(exc));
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
