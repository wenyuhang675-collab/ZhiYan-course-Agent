package com.digitalhuman.config;

import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Configuration;

/**
 * 解析队列配置。
 *
 * <p>为什么需要队列（2026-12-03）：
 * <ul>
 *   <li>原来 {@code @Async} 没有指定线程池，Spring Boot 默认池无上限 ——
 *       10 个人同时点解析就是 10 个并发云端调用，直接打出限流</li>
 *   <li>每个任务占一个线程空转轮询最多 20 分钟，线程白白浪费</li>
 * </ul>
 *
 * <p>改成「排队 + 固定 worker 数」后：
 * <ul>
 *   <li>并发可控（默认同时 2 个）</li>
 *   <li>超额任务排队，用户能看到队列位置而不是直接失败</li>
 *   <li>失败自动重试，不用人工盯着</li>
 * </ul>
 *
 * <p>配置示例（application.yml）：
 * <pre>
 * parse:
 *   queue:
 *     max-concurrent: 2          # 同时解析几个
 *     max-attempts: 3            # 失败重试次数
 *     stale-timeout-minutes: 30  # 多久没心跳算卡死
 *     scan-interval-ms: 5000     # 扫描间隔
 * </pre>
 */
@Data
@Configuration
@ConfigurationProperties(prefix = "parse.queue")
public class ParseQueueProperties {

    /**
     * 同时执行的最大任务数。
     *
     * <p>为什么默认 2：一次解析占一个云端调用名额（DashScope 有 QPS 限制），
     * 且视频上传/轮询会占用网络。2 个既能并行又不至于打爆。
     * 单机部署够用；将来多机部署应该改成分布式锁 + 每机额度。
     */
    private int maxConcurrent = 2;

    /**
     * 单个任务最多尝试次数（含首次）。
     *
     * <p>3 次 = 首次 + 2 次重试。为什么不是更多：
     * 云端失败多为网络抖动，3 次内基本能成功；
     * 若 3 次都失败，大概率是视频本身有问题（格式/时长），
     * 继续重试只是烧钱。
     */
    private int maxAttempts = 3;

    /**
     * 任务「卡死」判定：RUNNING 状态超过这个时长没有更新，视为 worker 挂了。
     *
     * <p>典型场景：服务重启时正在跑的任务，进程没了但数据库还是 RUNNING。
     * 没有这个机制，任务会永久卡住，用户看到「解析中」永远不动。
     */
    private int staleTimeoutMinutes = 30;

    /** 扫描间隔（毫秒）。5 秒一次，兼顾实时性和数据库压力。 */
    private long scanIntervalMs = 5000L;

    /**
     * 单个任务最长执行时间（分钟）。
     *
     * <p>超过就判超时失败。云端解析正常 47 秒，19 分钟视频最多 2 分钟；
     * 20 分钟上限足以覆盖网络极慢的情况，再久必然是异常。
     */
    private int jobTimeoutMinutes = 20;
}
