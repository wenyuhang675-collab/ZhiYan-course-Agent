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
     *
     * <p>注意：项目编译级别是 Java 8，不能用文本块，这里用字符串拼接。
     */
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select j from ParseJobEntity j "
         + "where j.courseId = :courseId "
         + "and j.status in ('QUEUED', 'RUNNING') "
         + "order by j.createdAt desc")
    List<ParseJobEntity> findActiveByCourseForUpdate(@Param("courseId") String courseId);

    Optional<ParseJobEntity> findFirstByCourseIdOrderByCreatedAtDesc(String courseId);

    List<ParseJobEntity> findByCourseIdOrderByCreatedAtDesc(String courseId);

    Page<ParseJobEntity> findAllByOrderByCreatedAtDesc(Pageable pageable);

    Page<ParseJobEntity> findByStatusOrderByCreatedAtDesc(String status, Pageable pageable);

    /** 同一视频文件是否已解析成功过（用于「可复用」提示）。 */
    Optional<ParseJobEntity> findFirstByFileHashAndStatusOrderByFinishedAtDesc(
            String fileHash, String status);

    long countByStatus(String status);
}
