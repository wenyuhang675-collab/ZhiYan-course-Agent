package com.digitalhuman.config;

import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

/**
 * HTTP 客户端配置。
 *
 * <p>两个 RestTemplate，超时策略不同：
 * <ul>
 *   <li>{@code restTemplate}（默认）—— 普通业务调用，读超时 30s</li>
 *   <li>{@code uploadRestTemplate} —— 上传视频用，读超时 10 分钟</li>
 * </ul>
 *
 * <p><b>为什么必须分开</b>：上传 100MB 视频经代理转发到 Python，
 * 再写盘，30 秒读超时必然失败（实测 42MB 传输约 5 秒，但 100MB 加上
 * Python 侧落盘与校验可能超过 30 秒）。而普通接口又不该容忍长时间挂起。
 */
@Configuration
public class RestTemplateConfig {

    /** 普通业务调用：连接 10s / 读取 30s。 */
    @Bean
    @Primary
    public RestTemplate restTemplate(RestTemplateBuilder builder) {
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(10_000);
        factory.setReadTimeout(30_000);
        return builder.requestFactory(() -> factory).build();
    }

    /**
     * 上传专用：连接 10s / 读取 10 分钟。
     *
     * <p>读超时给到 10 分钟是因为：100MB 经代理转发 + Python 落盘校验，
     * 在网络慢时可能达到分钟级。写超时由 SimpleClientHttpRequestFactory
     * 的 bufferRequestBody 控制，这里保持默认（内存缓冲）。
     */
    @Bean("uploadRestTemplate")
    public RestTemplate uploadRestTemplate(RestTemplateBuilder builder) {
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(10_000);
        factory.setReadTimeout(600_000);
        return builder.requestFactory(() -> factory).build();
    }
}
