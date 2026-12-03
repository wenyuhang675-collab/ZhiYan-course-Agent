package com.digitalhuman.dto.admin;

import jakarta.validation.constraints.NotNull;
import lombok.Data;

/** 触发解析请求。 */
@Data
public class ParseRequest {

    /** 小节 id（可空；课程只有一个视频时可省略） */
    private String sectionId;

    /**
     * 视频文件 sha256。
     *
     * <p>由上传接口算好后回填，用于「同一视频是否已解析过」的检查。
     * 传空则跳过该检查。
     */
    private String fileHash;

    /**
     * 强制重新解析。
     *
     * <p>默认 false：若同一视频已解析过，返回 409 并告知上次解析时间与节点数。
     * 这是防「反复对同一课程做覆盖写」的核心开关。
     */
    private Boolean force = false;

    /**
     * 期望的版本号（前端从 GET 接口拿到的 lastParse.version）。
     *
     * <p>用于乐观锁：不匹配说明数据已被他人改动，返回 409 要求刷新。
     * 可空 —— 为空时跳过版本校验（首次解析场景）。
     */
    private Integer expectedVersion;
}
