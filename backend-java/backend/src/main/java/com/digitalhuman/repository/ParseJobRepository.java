package com.digitalhuman.repository;

import com.digitalhuman.model.ParseJobEntity;
import jakarta.persistence.LockModeType;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface ParseJobRepository extends JpaRepository<ParseJobEntity, String> {

    /**
     * 查某课程「运行中」的任务，并加行锁。
     *
     * <p>这是防重复解析的核心：在事务内调用，若已有 RUNNING/QUEUED 任务，
     * 后续的 {@code FOR UPDATE} 会让并发请求排队，从而看到最新状态。
     */
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select j from ParseJobEntity j "
         + "where j.courseId = :courseId "
         + "and j.status in ('QUEUED', 'RUNNING') "
         + "order by j.createdAt desc")
    List<ParseJobEntity> findActiveByCourseForUpdate(@Param("courseId") String courseId);

    // ---------------------------------------------------------------- 队列（2026-12-03）

    /**
     * 取队首任务（先进先出），加悲观锁。
     *
     * <p>为什么必须加锁：多个 worker 同时扫描，不加锁会拿到同一条任务，
     * 导致同一任务被并行执行两遍（重复烧 ¥0.25 且有数据竞争）。
     *
     * <p>{@code Pageable} 用来限制只取 1 条 —— JPA 里没法直接写 LIMIT 1，
     * 加 {@code FOR UPDATE} 时也不能用 {@code findFirst} 那种派生方法。
     */
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select j from ParseJobEntity j "
         + "where j.status = 'QUEUED' "
         + "order by j.createdAt asc")
    List<ParseJobEntity> findQueueHeadForUpdate(Pageable pageable);

    /** 当前正在运行的任务（用于判断是否还有并发空位）。 */
    long countByStatus(String status);

    /** 取某状态下的全部任务（卡死检测用）。 */
    List<ParseJobEntity> findByStatus(String status);

    /**
     * 找「卡死」的 RUNNING 任务：心跳早于阈值。
     *
     * <p>典型来源是服务重启：进程没了，数据库还是 RUNNING，心跳不再更新。
     */
    /**
     * 找「卡死」的 RUNNING 任务：心跳早于 N 分钟前。
     *
     * <p><b>为什么用 nativeQuery 而不是 JPQL</b>（2026-12-03 踩的坑）：
     * 实体字段是 {@code OffsetDateTime}，JDBC URL 配了
     * {@code serverTimezone=Asia/Shanghai}。Hibernate 写入时按本地时间存，
     * 读取/比较时又按 UTC 解释，导致时间比较差 8 小时 ——
     * 表现为「卡死任务永远检测不到」。
     *
     * <p>改用原生 SQL 后，{@code NOW()} 和 {@code heartbeat_at} 都是数据库里
     * 同一套时区的墙上时间，比较一定准确，不经过任何 Java 侧转换。
     */
    @Query(value = "SELECT * FROM parse_jobs "
                 + "WHERE status = 'RUNNING' "
                 + "AND (heartbeat_at IS NULL "
                 + "     OR heartbeat_at < DATE_SUB(NOW(), INTERVAL :minutes MINUTE))",
           nativeQuery = true)
    List<ParseJobEntity> findStaleRunning(@Param("minutes") int minutes);

    /** 某课程的任务（含排队中，用于展示队列位置）。 */
    List<ParseJobEntity> findByCourseIdAndStatusOrderByCreatedAtAsc(
            String courseId, String status);

    Optional<ParseJobEntity> findFirstByCourseIdOrderByCreatedAtDesc(String courseId);

    List<ParseJobEntity> findByCourseIdOrderByCreatedAtDesc(String courseId);

    Page<ParseJobEntity> findAllByOrderByCreatedAtDesc(Pageable pageable);

    Page<ParseJobEntity> findByStatusOrderByCreatedAtDesc(String status, Pageable pageable);

    /** 同一视频文件是否已解析成功过（用于「可复用」提示）。 */
    Optional<ParseJobEntity> findFirstByFileHashAndStatusOrderByFinishedAtDesc(
            String fileHash, String status);
}
