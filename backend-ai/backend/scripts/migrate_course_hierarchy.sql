-- ============================================================
-- 课程层级改造 + 后台管理 数据库迁移
-- 日期：2026-12-03
-- 决策：
--   ① 大课程只做分类，不赋予业务语义
--   ② ef0884f8 保留 012 视频，cfc23b28 清空
--   ③ 上传后手动触发解析
-- ============================================================

USE ai_pp;

-- ------------------------------------------------------------
-- 1. 大课程（分类）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS course_groups (
    id          char(36)     NOT NULL,
    title       varchar(255) NOT NULL,
    description text         NULL,
    cover_url   text         NULL,
    sort_order  int          NOT NULL DEFAULT 0,
    created_at  datetime     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  datetime     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_groups_title (title)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='大课程（仅分类）';

-- ------------------------------------------------------------
-- 2. courses 增加字段
-- ------------------------------------------------------------
ALTER TABLE courses
    ADD COLUMN group_id   char(36)    NULL COMMENT '所属大课程（可空）' AFTER id,
    ADD COLUMN code       varchar(64) NULL COMMENT '业务唯一标识（URL 友好）' AFTER title,
    ADD COLUMN sort_order int         NOT NULL DEFAULT 0 AFTER category,
    ADD COLUMN updated_at datetime    NOT NULL DEFAULT CURRENT_TIMESTAMP
                                      ON UPDATE CURRENT_TIMESTAMP AFTER created_at;

ALTER TABLE courses ADD UNIQUE KEY uk_courses_code (code);
CREATE INDEX idx_courses_group ON courses(group_id, sort_order);

-- ------------------------------------------------------------
-- 3. course_sections 防重复
-- ------------------------------------------------------------
-- 同一课程内 order_index 唯一
ALTER TABLE course_sections
    ADD UNIQUE KEY uk_section_course_order (course_id, order_index);

-- ------------------------------------------------------------
-- 4. 解析任务表
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS parse_jobs (
    id           char(36)     NOT NULL,
    course_id    char(36)     NOT NULL,
    section_id   char(36)     NULL,
    asset_id     varchar(32)  NULL COMMENT 'Zhiyan 侧资产 id',
    file_hash    varchar(64)  NULL COMMENT '视频文件 sha256',
    status       varchar(16)  NOT NULL DEFAULT 'QUEUED'
                              COMMENT 'QUEUED|RUNNING|READY|FAILED|CANCELLED',
    progress     double       NOT NULL DEFAULT 0,
    stage        varchar(32)  NULL,
    node_count   int          NOT NULL DEFAULT 0,
    error        varchar(1000) NULL,
    version      int          NOT NULL DEFAULT 0 COMMENT '乐观锁，防并发覆盖',
    started_at   datetime     NULL,
    finished_at  datetime     NULL,
    created_by   char(36)     NULL,
    created_at   datetime     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at   datetime     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_jobs_course (course_id, created_at),
    KEY idx_jobs_status (status),
    KEY idx_jobs_hash (file_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='解析任务';

-- ------------------------------------------------------------
-- 5. 迁移现有数据
-- ------------------------------------------------------------

-- 5.1 建一个大课程作为默认分类
SET @grp_id = 'grp-default-0000-0000-000000000001';
INSERT INTO course_groups (id, title, description, sort_order)
VALUES (@grp_id, '操作系统', '默认分类（迁移时创建）', 0)
ON DUPLICATE KEY UPDATE title = VALUES(title);

-- 5.2 所有课程的 group_id 指向它
UPDATE courses SET group_id = @grp_id WHERE group_id IS NULL;

-- 5.3 生成 code（用 id 前 8 位，保证唯一且不变）
UPDATE courses SET code = CONCAT('course-', SUBSTRING(id, 1, 8)) WHERE code IS NULL OR code = '';

-- 5.4 处理共用视频：cfc23b28 清空 video_url
--     （保留 ef0884f8，它有 8 个知识点解析结果）
UPDATE course_sections
SET video_url = ''
WHERE course_id = 'cfc23b28-bfb9-11f0-a078-d4939027e4ff';

-- 5.5 给已有解析结果的课程补一条历史 job（便于后台展示「上次解析时间」）
INSERT INTO parse_jobs (id, course_id, status, progress, node_count, finished_at, created_at)
SELECT
    CONCAT('job-hist-', SUBSTRING(c.id, 1, 23)),
    c.id,
    'READY',
    1.0,
    0,
    NOW(),
    NOW()
FROM courses c
WHERE c.id IN (
    '8959e440-c534-11f0-bbfe-d4939027e4ff',
    '6720d5d5-c534-11f0-bbfe-d4939027e4ff',
    '764d1773-c52f-11f0-bbfe-d4939027e4ff',
    'ef0884f8-c52e-11f0-bbfe-d4939027e4ff'
)
ON DUPLICATE KEY UPDATE status = VALUES(status);
