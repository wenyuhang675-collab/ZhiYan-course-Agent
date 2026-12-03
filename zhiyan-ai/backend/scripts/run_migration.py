"""执行课程层级迁移（逐步执行，每步报告）。"""
import sys

import pymysql

SQL = r"D:\rag\Zhiyan-Agent\backend\scripts\migrate_course_hierarchy.sql"

conn = pymysql.connect(
    host="localhost", user="root", password="wyh250250250",
    database="ai_pp", charset="utf8mb4", autocommit=True,
)
cur = conn.cursor()


def run(desc: str, sql: str, ignore_exists: bool = True) -> bool:
    try:
        cur.execute(sql)
        print(f"  OK   {desc}")
        return True
    except Exception as exc:
        msg = str(exc)
        if ignore_exists and ("Duplicate" in msg or "already exists" in msg
                              or "Duplicate column" in msg):
            print(f"  SKIP {desc}（已存在）")
            return True
        print(f"  FAIL {desc}")
        print(f"       {msg[:200]}")
        return False


print("=" * 60)
print("课程层级迁移")
print("=" * 60)

print("\n[1] 建 course_groups")
run("CREATE TABLE course_groups", """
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='大课程（仅分类）'
""")

print("\n[2] courses 加字段")
for col, ddl in [
    ("group_id", "ALTER TABLE courses ADD COLUMN group_id char(36) NULL AFTER id"),
    ("code", "ALTER TABLE courses ADD COLUMN code varchar(64) NULL AFTER title"),
    ("sort_order", "ALTER TABLE courses ADD COLUMN sort_order int NOT NULL DEFAULT 0 AFTER category"),
    ("updated_at", "ALTER TABLE courses ADD COLUMN updated_at datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP AFTER created_at"),
]:
    run(f"ADD COLUMN {col}", ddl)

print("\n[3] courses 加索引")
run("UNIQUE uk_courses_code", "ALTER TABLE courses ADD UNIQUE KEY uk_courses_code (code)")
run("INDEX idx_courses_group", "CREATE INDEX idx_courses_group ON courses(group_id, sort_order)")

print("\n[4] course_sections 加约束")
run("UNIQUE uk_section_course_order",
    "ALTER TABLE course_sections ADD UNIQUE KEY uk_section_course_order (course_id, order_index)")

print("\n[5] 建 parse_jobs")
run("CREATE TABLE parse_jobs", """
CREATE TABLE IF NOT EXISTS parse_jobs (
    id           char(36)     NOT NULL,
    course_id    char(36)     NOT NULL,
    section_id   char(36)     NULL,
    asset_id     varchar(32)  NULL,
    file_hash    varchar(64)  NULL,
    status       varchar(16)  NOT NULL DEFAULT 'QUEUED',
    progress     double       NOT NULL DEFAULT 0,
    stage        varchar(32)  NULL,
    node_count   int          NOT NULL DEFAULT 0,
    error        varchar(1000) NULL,
    version      int          NOT NULL DEFAULT 0,
    started_at   datetime     NULL,
    finished_at  datetime     NULL,
    created_by   char(36)     NULL,
    created_at   datetime     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at   datetime     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_jobs_course (course_id, created_at),
    KEY idx_jobs_status (status),
    KEY idx_jobs_hash (file_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='解析任务'
""")

print("\n[6] 迁移数据")
GRP = "grp-default-0000-0000-000000000001"
run("建默认大课程", f"""
INSERT INTO course_groups (id, title, description, sort_order)
VALUES ('{GRP}', '操作系统', '默认分类（迁移时创建）', 0)
ON DUPLICATE KEY UPDATE title = VALUES(title)
""")
cur.execute(f"UPDATE courses SET group_id='{GRP}' WHERE group_id IS NULL OR group_id=''")
print(f"  OK   绑定 group_id：{cur.rowcount} 行")
cur.execute("UPDATE courses SET code=CONCAT('course-', SUBSTRING(id,1,8)) WHERE code IS NULL OR code=''")
print(f"  OK   生成 code：{cur.rowcount} 行")
cur.execute("""UPDATE course_sections SET video_url=''
               WHERE course_id='cfc23b28-bfb9-11f0-a078-d4939027e4ff'""")
print(f"  OK   清空 cfc23b28 视频：{cur.rowcount} 行")

print("\n[7] 验证")
cur.execute("select id, title, code, group_id from courses order by created_at")
print("  课程:")
for r in cur.fetchall():
    print(f"    {r[0][:8]}  code={r[2]:14s} grp={str(r[3])[:12]:14s} {r[1][:20]}")
cur.execute("""select course_id, video_url from course_sections
               where video_url != '' order by course_id""")
print("  有视频的课程:")
for r in cur.fetchall():
    print(f"    {r[0][:8]}  {r[1]}")
cur.execute("select count(*) from parse_jobs")
print(f"  parse_jobs 行数: {cur.fetchone()[0]}")

conn.close()
print("\n迁移完成")
