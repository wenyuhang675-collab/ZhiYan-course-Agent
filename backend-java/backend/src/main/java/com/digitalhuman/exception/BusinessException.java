package com.digitalhuman.exception;

/**
 * 业务异常。
 *
 * <p>用于表达「请求本身合法，但业务规则不允许」的情况，
 * 例如：课程已有解析任务在跑、版本冲突、视频已被其他课程绑定。
 *
 * <p>{@link GlobalExceptionHandler} 会把它转成对应的 HTTP 状态码 +
 * 结构化的 JSON（含 message 和可选的 detail），前端可直接展示。
 */
public class BusinessException extends RuntimeException {

    private final int status;

    public BusinessException(int status, String message) {
        super(message);
        this.status = status;
    }

    public BusinessException(String message) {
        this(400, message);
    }

    public int getStatus() {
        return status;
    }
}
