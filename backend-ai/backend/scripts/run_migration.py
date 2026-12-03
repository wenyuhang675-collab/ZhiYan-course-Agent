"""执行课程层级迁移（逐步执行，每步报告）。

凭据从环境变量读取，不写死在代码里：
    MYSQL_HOST / MYSQL_PORT / MYSQL_USER / MYSQL_PASSWORD / MYSQL_DATABASE

用法：
    # Windows PowerShell
    $env:MYSQL_PASSWORD = "your-password"
    python scripts/run_migration.py

    # 或有 backend/.env 时自动加载（config.py 会 load_dotenv）
"""
import os
import sys
from pathlib import Path

import pymysql

# SQL 脚本与本文件同目录，避免硬编码绝对路径
SQL = Path(__file__).resolve().parent / "migrate_course_hierarchy.sql"

HOST = os.getenv("MYSQL_HOST", "localhost")
PORT = int(os.getenv("MYSQL_PORT", "3306"))
USER = os.getenv("MYSQL_USER", "root")
PASSWORD = os.getenv("MYSQL_PASSWORD", "")
DATABASE = os.getenv("MYSQL_DATABASE", "ai_pp")

if not PASSWORD:
    print("缺少 MYSQL_PASSWORD 环境变量。")
    print("  PowerShell: $env:MYSQL_PASSWORD = 'your-password'")
    print("  或在 backend/.env 里设置 MYSQL_PASSWORD=...")
    sys.exit(2)

if not SQL.exists():
    print(f"迁移脚本不存在: {SQL}")
    sys.exit(2)

conn = pymysql.connect(
    host=HOST, port=PORT, user=USER, password=PASSWORD,
    database=DATABASE, charset="utf8mb4", autocommit=True,
)
cur = conn.cursor()


def run(desc: str, sql: str, ignore_exists: bool = True) -> bool:
    try:
        cur.execute(sql)
        print(f"  OK   {desc}")
        return True
    except Exception as exc:  # noqa: BLE001
        msg = str(exc)
        if ignore_exists and ("Duplicate" in msg or "already exists" in msg
                              or "Duplicate column" in msg):
            print(f"  SKIP {desc}（已存在）")
            return True
        print(f"  FAIL {desc}")
        print(f"       {msg[:200]}")
        return False


print("=" * 60)
print(f"课程层级迁移  ->  {HOST}:{PORT}/{DATABASE}")
print("=" * 60)
print(f"SQL 脚本: {SQL.name}")

# 直接执行整个脚本（脚本本身已做 IF NOT EXISTS 处理）
try:
    script = SQL.read_text(encoding="utf-8")
    # 去掉注释行后按分号切分（简单实现，脚本不含存储过程）
    statements = [s.strip() for s in script.split(";") if s.strip()]
    for stmt in statements:
        # 跳过纯注释块
        lines = [ln for ln in stmt.splitlines() if not ln.strip().startswith("--")]
        body = "\n".join(lines).strip()
        if not body or body.upper() in {"USE AI_PP"}:
            continue
        run(body.splitlines()[0][:60], body)
except Exception as exc:  # noqa: BLE001
    print(f"执行失败: {exc}")
    sys.exit(1)

print()
print("=" * 60)
print("验证结果")
print("=" * 60)

cur.execute("SELECT id, title, code, group_id FROM courses ORDER BY created_at")
print("  课程:")
for r in cur.fetchall():
    print(f"    {r[0][:8]}  code={str(r[2]):16s} group={str(r[3])[:14]:16s} {r[1][:20]}")

cur.execute("SELECT course_id, video_url FROM course_sections WHERE video_url != ''")
print("  有视频的课程:")
for r in cur.fetchall():
    print(f"    {r[0][:8]}  {r[1]}")

cur.execute("SELECT COUNT(*) FROM parse_jobs")
print(f"  parse_jobs: {cur.fetchone()[0]} 条")

conn.close()
print("\n迁移完成")
