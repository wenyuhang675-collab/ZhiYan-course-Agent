package com.digitalhuman;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

/**
 * 启动类。
 *
 * <p>{@code @EnableAsync}（2026-12-03 新增）：后台解析任务用
 * {@code @Async} 异步执行，不阻塞 HTTP 请求。见 {@code ParseExecutor}。
 */
@SpringBootApplication
@EnableAsync
public class DigitalHumanApplication {

    public static void main(String[] args) {
        SpringApplication.run(DigitalHumanApplication.class, args);
    }
}
