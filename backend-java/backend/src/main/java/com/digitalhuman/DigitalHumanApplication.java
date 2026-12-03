package com.digitalhuman;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.annotation.EnableScheduling;

/**
 * 启动类。
 *
 * <p>{@code @EnableAsync}：其他后台异步任务用（如邮件、通知）。
 * 注意**解析任务不再走 @Async** —— 统一由 {@code ParseQueueScheduler}
 * 的固定线程池调度，避免两套并发机制打架。
 *
 * <p>{@code @EnableScheduling}（2026-12-03 新增）：解析队列靠定时扫描出队，
 * 没有这个注解 {@code @Scheduled} 不会生效，任务会永远卡在 QUEUED。
 */
@SpringBootApplication
@EnableAsync
@EnableScheduling
public class DigitalHumanApplication {

    public static void main(String[] args) {
        SpringApplication.run(DigitalHumanApplication.class, args);
    }
}
