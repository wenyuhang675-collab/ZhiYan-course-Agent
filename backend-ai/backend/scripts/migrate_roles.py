#!/usr/bin/env python
"""权限体系数据库迁移：三角色 + 审核状态。

角色：
  ADMIN    管理员（全部权限）
  OPERATOR 运营（审核 + 解析）
  EDITOR   后台用户（上传 + 编辑）

幂等：每步都会检查是否已存在，可重复执行。
"""
import pymysql

DB = dict(host="localhost", user="root", password="wyh250250250",
          database="ai_pp", charset="utf8mb4", autocommit=True)


def column_exists(cur, table: str, column: str) -> bool:
    cur.execute(
        """SELECT COUNT(*) FROM information_schema.COLUMNS
           WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND COLUMN_NAME=%s""",
        (DB["database"], table, column),
    )
    return cur.fetchone()[0] > 0


def index_exists(cur, table: str, index: str) -> bool:
    cur.execute(
        """SELECT COUNT(*) FROM information_schema.STATISTICS
           WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND INDEX_NAME=%s""",
        (DB["database"], table, index),
    )
    return cur.fetchone()[0] > 0


def main() -> None:
    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    print("=" * 70)
    print("权限体系迁移")
    print("=" * 70)

    # ---------- 1. users.role ----------
    print("\n[1] users 表加 role")
    if column_exists(cur, "users", "role"):
        print("  SKIP 已存在")
    else:
        cur.execute("""
            ALTER TABLE users
            ADD COLUMN role VARCHAR(16) NOT NULL DEFAULT 'EDITOR'
            COMMENT 'ADMIN | OPERATOR | EDITOR'
        """)
        print("  OK 添加 role 列（默认 EDITOR）")

    if not index_exists(cur, "users", "idx_users_role"):
        cur.execute("CREATE INDEX idx_users_role ON users(role)")
        print("  OK 添加 idx_users_role")
    else:
        print("  SKIP idx_users_role 已存在")

    # ---------- 2. courses 审核字段 ----------
    print("\n[2] courses 表加审核字段")
    course_cols = [
        ("review_status", "VARCHAR(16) NOT NULL DEFAULT 'PENDING' "
                          "COMMENT 'PENDING|APPROVED|REJECTED|OFFLINE'"),
        ("review_note", "VARCHAR(1000) NULL COMMENT '审核意见'"),
        ("reviewed_by", "char(36) NULL COMMENT '审核人 id'"),
        ("reviewed_at", "datetime NULL"),
        ("owner_id", "char(36) NULL COMMENT '创建者 id（EDITOR）'"),
    ]
    for col, ddl in course_cols:
        if column_exists(cur, "courses", col):
            print(f"  SKIP {col} 已存在")
        else:
            cur.execute(f"ALTER TABLE courses ADD COLUMN {col} {ddl}")
            print(f"  OK 添加 {col}")

    for idx, ddl in [
        ("idx_courses_review", "CREATE INDEX idx_courses_review "
                               "ON courses(review_status, created_at)"),
        ("idx_courses_owner", "CREATE INDEX idx_courses_owner ON courses(owner_id)"),
    ]:
        if not index_exists(cur, "courses", idx):
            cur.execute(ddl)
            print(f"  OK 添加 {idx}")
        else:
            print(f"  SKIP {idx} 已存在")

    # ---------- 3. 初始化现有数据 ----------
    print("\n[3] 初始化数据")
    cur.execute("""UPDATE courses SET review_status='APPROVED'
                   WHERE review_status IS NULL OR review_status='PENDING'""")
    print(f"  OK 现有课程标记为 APPROVED：{cur.rowcount} 门")

    # 保留的账号里，把第一个 QQ 账号设为 ADMIN（真正的项目所有者）
    cur.execute("""SELECT id, email FROM users
                   WHERE email LIKE '%@qq.com' ORDER BY created_at LIMIT 1""")
    row = cur.fetchone()
    if row:
        cur.execute("UPDATE users SET role='ADMIN' WHERE id=%s", (row[0],))
        print(f"  OK {row[1]} 设为 ADMIN")

    # 其余保留账号默认 EDITOR（已经默认），额外设一个 OPERATOR 便于测试
    cur.execute("""SELECT id, email FROM users
                   WHERE email='admin2@test.local' LIMIT 1""")
    row = cur.fetchone()
    if row:
        cur.execute("UPDATE users SET role='ADMIN' WHERE id=%s", (row[0],))
        print(f"  OK admin2@test.local 设为 ADMIN（测试用）")

    # ---------- 4. 验证 ----------
    print("\n[4] 验证")
    cur.execute("SELECT role, COUNT(*) FROM users GROUP BY role")
    print("  用户角色分布:")
    for r in cur.fetchall():
        print(f"    {r[0]:10s} {r[1]}")

    cur.execute("SELECT review_status, COUNT(*) FROM courses GROUP BY review_status")
    print("  课程审核状态:")
    for r in cur.fetchall():
        print(f"    {r[0]:10s} {r[1]}")

    print("\n  用户明细:")
    cur.execute("SELECT id, email, nickname, role FROM users ORDER BY role, created_at")
    for r in cur.fetchall():
        print(f"    {r[3]:10s} {r[1]:34s} {r[2]}")

    conn.close()
    print("\n迁移完成")


if __name__ == "__main__":
    main()
