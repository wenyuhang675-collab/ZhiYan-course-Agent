"""会话、消息、摘要与学习画像的 SQLite 存储。"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from ..config import DB_PATH

_local = threading.local()
_init_lock = threading.Lock()
_initialized = False

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    course_id TEXT NOT NULL,
    user_id TEXT NOT NULL DEFAULT 'local',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    citations TEXT,
    tool_calls TEXT,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, created_at);
CREATE TABLE IF NOT EXISTS summaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS profile (
    user_id TEXT NOT NULL DEFAULT 'local',
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    updated_at REAL NOT NULL,
    PRIMARY KEY (user_id, key)
);
CREATE TABLE IF NOT EXISTS video_courses (
    id TEXT PRIMARY KEY,              -- slug，如 deadlock
    title TEXT NOT NULL,
    category TEXT,                    -- 所属课程名，如「操作系统」
    note TEXT,                        -- 内容类型备注
    source TEXT,                      -- 视频文件名
    source_path TEXT,                 -- 视频绝对路径
    duration REAL NOT NULL DEFAULT 0,
    node_count INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS video_nodes (
    id TEXT PRIMARY KEY,              -- {course_id}:{node_index}
    course_id TEXT NOT NULL,
    node_index INTEGER NOT NULL,
    start_seconds REAL NOT NULL,
    end_seconds REAL NOT NULL,
    title TEXT NOT NULL,
    summary TEXT,
    key_points TEXT,                  -- JSON 数组
    terms TEXT,                       -- JSON 数组
    slide_text TEXT,                  -- PPT OCR 原文
    narration TEXT,                   -- 语音转写
    teacher_additions TEXT,           -- JSON 数组
    ocr_confidence REAL DEFAULT 0,
    merged_count INTEGER DEFAULT 1,
    frame TEXT,
    created_at REAL NOT NULL,
    UNIQUE(course_id, node_index)
);
CREATE INDEX IF NOT EXISTS idx_video_nodes_course_time
    ON video_nodes(course_id, start_seconds);
CREATE TABLE IF NOT EXISTS study_notes (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL DEFAULT 'local',
    course_id TEXT NOT NULL,
    node_index INTEGER,
    anchor_seconds REAL,           -- 视频时间点，点击可跳回
    title TEXT,
    content TEXT NOT NULL,
    source TEXT,                   -- AUTO_SUMMARY | TEACHER_ADDITION | MANUAL | USER_QUESTION
    tags TEXT,                     -- JSON 数组
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notes_course ON study_notes(course_id, created_at);
CREATE TABLE IF NOT EXISTS video_assets (
    id              TEXT PRIMARY KEY,
    owner_user_id   TEXT NOT NULL DEFAULT 'local',
    course_id       TEXT,
    title           TEXT NOT NULL,
    slug            TEXT,
    source_type     TEXT NOT NULL DEFAULT 'UPLOAD',
    original_path   TEXT,
    duration        REAL DEFAULT 0,
    size_bytes      INTEGER DEFAULT 0,
    file_hash       TEXT,
    content_kind    TEXT DEFAULT 'UNKNOWN',
    kind_confidence REAL DEFAULT 0,
    kind_reason     TEXT,
    status          TEXT NOT NULL DEFAULT 'UPLOADED',
    stage           TEXT,
    stage_detail    TEXT,
    started_at      REAL,
    progress        REAL DEFAULT 0,
    error_message   TEXT,
    node_count      INTEGER DEFAULT 0,
    created_at      REAL NOT NULL,
    updated_at      REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_assets_owner ON video_assets(owner_user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_assets_status ON video_assets(status);
CREATE TABLE IF NOT EXISTS quizzes (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    chapter TEXT NOT NULL,
    questions TEXT NOT NULL,
    answers TEXT NOT NULL,
    score REAL NOT NULL,
    total INTEGER NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_quizzes_session ON quizzes(session_id, created_at);
"""


def _column_exists(conn: sqlite3.Connection, table: str, column: str) -> bool:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return any(r["name"] == column for r in rows)


def _migrate_user_id(conn: sqlite3.Connection) -> None:
    """把已有数据库升级到「多用户隔离」结构。

    SQLite 不支持 ADD COLUMN 带 NOT NULL DEFAULT 之外的花样，也不需要，
    这里只补列；新表在 SCHEMA 里已经是完整结构。
    """
    # sessions.user_id
    if not _column_exists(conn, "sessions", "user_id"):
        conn.execute("ALTER TABLE sessions ADD COLUMN user_id TEXT NOT NULL DEFAULT 'local'")
    # profile 从单列主键改成 (user_id, key) 复合主键 —— 需要重建表
    if not _column_exists(conn, "profile", "user_id"):
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS profile_new (
                user_id TEXT NOT NULL DEFAULT 'local',
                key TEXT NOT NULL,
                value TEXT NOT NULL,
                updated_at REAL NOT NULL,
                PRIMARY KEY (user_id, key)
            )
            """
        )
        conn.execute(
            "INSERT OR REPLACE INTO profile_new(user_id, key, value, updated_at)"
            " SELECT 'local', key, value, updated_at FROM profile"
        )
        conn.execute("DROP TABLE profile")
        conn.execute("ALTER TABLE profile_new RENAME TO profile")
    # study_notes.user_id 已存在（建表时就带），无需处理


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def get_conn() -> sqlite3.Connection:
    global _initialized
    conn = getattr(_local, "conn", None)
    if conn is None:
        Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
        conn = _connect()
        _local.conn = conn
    if not _initialized:
        with _init_lock:
            if not _initialized:
                conn.executescript(SCHEMA)
                _migrate_user_id(conn)
                conn.commit()
                _initialized = True
    return conn


# ---------------------------------------------------------------- sessions


def create_session(course_id: str, title: str = "新对话", user_id: str = "local") -> dict[str, Any]:
    sid = uuid.uuid4().hex[:12]
    now = time.time()
    conn = get_conn()
    conn.execute(
        "INSERT INTO sessions(id, title, course_id, user_id, created_at, updated_at)"
        " VALUES(?,?,?,?,?,?)",
        (sid, title, course_id, user_id, now, now),
    )
    conn.commit()
    return {
        "id": sid,
        "title": title,
        "course_id": course_id,
        "user_id": user_id,
        "updated_at": now,
    }


def get_session(sid: str, user_id: str | None = None) -> dict[str, Any] | None:
    if user_id is None:
        row = get_conn().execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
    else:
        row = get_conn().execute(
            "SELECT * FROM sessions WHERE id=? AND user_id=?", (sid, user_id)
        ).fetchone()
    return dict(row) if row else None


def list_sessions(user_id: str = "local") -> list[dict[str, Any]]:
    rows = get_conn().execute(
        """
        SELECT s.id, s.title, s.course_id, s.user_id, s.updated_at,
               (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count
        FROM sessions s WHERE s.user_id = ? ORDER BY s.updated_at DESC
        """,
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def delete_session(sid: str) -> None:
    conn = get_conn()
    conn.execute("DELETE FROM messages WHERE session_id=?", (sid,))
    conn.execute("DELETE FROM summaries WHERE session_id=?", (sid,))
    conn.execute("DELETE FROM sessions WHERE id=?", (sid,))
    conn.commit()


def touch_session(sid: str, title: str | None = None) -> None:
    conn = get_conn()
    if title:
        conn.execute("UPDATE sessions SET updated_at=?, title=? WHERE id=?", (time.time(), title, sid))
    else:
        conn.execute("UPDATE sessions SET updated_at=? WHERE id=?", (time.time(), sid))
    conn.commit()


def auto_title(sid: str, first_message: str) -> None:
    title = first_message.strip().replace("\n", " ")[:20] or "新对话"
    touch_session(sid, title)


# ---------------------------------------------------------------- messages


def add_message(
    sid: str,
    role: str,
    content: str,
    citations: list[dict] | None = None,
    tool_calls: list[dict] | None = None,
) -> str:
    mid = uuid.uuid4().hex[:12]
    conn = get_conn()
    conn.execute(
        "INSERT INTO messages(id, session_id, role, content, citations, tool_calls, created_at)"
        " VALUES(?,?,?,?,?,?,?)",
        (
            mid,
            sid,
            role,
            content,
            json.dumps(citations or [], ensure_ascii=False),
            json.dumps(tool_calls or [], ensure_ascii=False),
            time.time(),
        ),
    )
    conn.commit()
    return mid


def list_messages(sid: str, limit: int | None = None) -> list[dict[str, Any]]:
    sql = "SELECT * FROM messages WHERE session_id=? ORDER BY created_at ASC"
    rows = get_conn().execute(sql, (sid,)).fetchall()
    items = []
    for r in rows:
        d = dict(r)
        d["citations"] = json.loads(d["citations"] or "[]")
        d["tool_calls"] = json.loads(d["tool_calls"] or "[]")
        items.append(d)
    if limit:
        items = items[-limit:]
    return items


def count_messages(sid: str) -> int:
    row = get_conn().execute("SELECT COUNT(*) AS c FROM messages WHERE session_id=?", (sid,)).fetchone()
    return int(row["c"]) if row else 0


# ---------------------------------------------------------------- summaries


def latest_summary(sid: str) -> str:
    row = get_conn().execute(
        "SELECT content FROM summaries WHERE session_id=? ORDER BY id DESC LIMIT 1", (sid,)
    ).fetchone()
    return row["content"] if row else ""


def save_summary(sid: str, content: str) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT INTO summaries(session_id, content, created_at) VALUES(?,?,?)",
        (sid, content, time.time()),
    )
    conn.commit()


# ---------------------------------------------------------------- profile


def get_profile(user_id: str = "local") -> dict[str, str]:
    rows = get_conn().execute(
        "SELECT key, value FROM profile WHERE user_id=? ORDER BY updated_at ASC",
        (user_id,),
    ).fetchall()
    return {r["key"]: r["value"] for r in rows}


def set_profile(key: str, value: str, user_id: str = "local") -> None:
    conn = get_conn()
    conn.execute(
        "INSERT INTO profile(user_id, key, value, updated_at) VALUES(?,?,?,?)"
        " ON CONFLICT(user_id, key) DO UPDATE SET"
        " value=excluded.value, updated_at=excluded.updated_at",
        (user_id, key, value, time.time()),
    )
    conn.commit()


def clear_profile(user_id: str = "local") -> None:
    conn = get_conn()
    conn.execute("DELETE FROM profile WHERE user_id=?", (user_id,))
    conn.commit()


# ---------------------------------------------------------------- quizzes


def save_quiz(
    quiz_id: str,
    session_id: str,
    chapter: str,
    questions: list[dict],
    answers: dict,
    score: float,
    total: int,
) -> None:
    """保存一次练习作答（answers 形如 {题号: 选项或文本}）。"""
    conn = get_conn()
    conn.execute(
        "INSERT INTO quizzes(id, session_id, chapter, questions, answers, score, total, created_at)"
        " VALUES(?,?,?,?,?,?,?,?)"
        " ON CONFLICT(id) DO UPDATE SET answers=excluded.answers, score=excluded.score",
        (
            quiz_id,
            session_id,
            chapter,
            json.dumps(questions, ensure_ascii=False),
            json.dumps(answers, ensure_ascii=False),
            score,
            total,
            time.time(),
        ),
    )
    conn.commit()


def get_quiz(quiz_id: str) -> dict[str, Any] | None:
    row = get_conn().execute("SELECT * FROM quizzes WHERE id=?", (quiz_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["questions"] = json.loads(d["questions"] or "[]")
    d["answers"] = json.loads(d["answers"] or "{}")
    return d


def quiz_stats(limit: int = 20) -> dict[str, Any]:
    """练习统计：总次数、平均分、按章节的正确率。"""
    rows = get_conn().execute(
        "SELECT chapter, score, total, created_at FROM quizzes ORDER BY created_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    if not rows:
        return {"attempts": 0, "avg_score": 0.0, "by_chapter": []}
    by_chapter: dict[str, dict[str, float]] = {}
    for r in rows:
        c = r["chapter"] or "未分类"
        slot = by_chapter.setdefault(c, {"correct": 0.0, "total": 0.0, "attempts": 0.0})
        slot["correct"] += float(r["score"])
        slot["total"] += float(r["total"])
        slot["attempts"] += 1
    chapters = [
        {
            "chapter": c,
            "accuracy": round(v["correct"] / v["total"], 2) if v["total"] else 0.0,
            "attempts": int(v["attempts"]),
            "questions": int(v["total"]),
        }
        for c, v in by_chapter.items()
    ]
    return {
        "attempts": len(rows),
        "avg_score": round(sum(float(r["score"]) for r in rows) / len(rows), 2),
        "by_chapter": chapters,
    }
