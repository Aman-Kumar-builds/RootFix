"""SQLite database setup and helper utilities for RootFix."""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

DB_PATH = os.path.join(os.path.dirname(__file__), "rootfix.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def db_session():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    """Create all required tables if they do not exist."""
    with db_session() as conn:
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS complaints (
                id TEXT PRIMARY KEY,
                text TEXT NOT NULL,
                department TEXT NOT NULL,
                district TEXT NOT NULL,
                block TEXT NOT NULL,
                category TEXT NOT NULL,
                created_date TEXT NOT NULL,
                status TEXT NOT NULL,
                reopened TEXT NOT NULL,
                repeat_of TEXT DEFAULT '',
                resolution_note TEXT DEFAULT '',
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                cluster_id INTEGER,
                resolution_quality_score REAL,
                is_vague_closure INTEGER DEFAULT 0,
                predicted_category TEXT
            );

            CREATE TABLE IF NOT EXISTS clusters (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                title_hi TEXT DEFAULT '',
                root_cause TEXT NOT NULL,
                root_cause_hi TEXT DEFAULT '',
                department TEXT NOT NULL,
                category TEXT NOT NULL,
                district TEXT NOT NULL,
                block TEXT NOT NULL,
                complaint_count INTEGER NOT NULL,
                repeat_count INTEGER NOT NULL,
                repeat_rate REAL NOT NULL,
                avg_resolution_score REAL NOT NULL,
                sample_texts TEXT DEFAULT '[]',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS recommendations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cluster_id INTEGER NOT NULL,
                action_en TEXT NOT NULL,
                action_hi TEXT NOT NULL,
                why_en TEXT NOT NULL,
                why_hi TEXT NOT NULL,
                priority TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                llm_source TEXT NOT NULL DEFAULT 'rule-based',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('officer', 'admin')),
                full_name TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                approved_by TEXT DEFAULT '',
                approved_at TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS officer_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recommendation_id INTEGER NOT NULL,
                cluster_id INTEGER NOT NULL,
                decision TEXT NOT NULL,
                officer_note TEXT DEFAULT '',
                user_id INTEGER,
                username TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS interventions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cluster_id INTEGER NOT NULL,
                district TEXT NOT NULL,
                block TEXT NOT NULL,
                department TEXT NOT NULL,
                action_taken TEXT NOT NULL,
                action_date TEXT NOT NULL,
                officer_name TEXT NOT NULL,
                user_id INTEGER,
                username TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                actor TEXT NOT NULL,
                username TEXT DEFAULT '',
                event_type TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                summary TEXT NOT NULL,
                details TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_key TEXT UNIQUE NOT NULL,
                alert_type TEXT NOT NULL,
                district TEXT NOT NULL,
                block TEXT NOT NULL,
                category TEXT NOT NULL,
                cluster_id INTEGER,
                change_summary TEXT NOT NULL,
                message_en TEXT NOT NULL,
                message_hi TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                updated_by TEXT DEFAULT '',
                updated_at TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS llm_cache (
                cache_key TEXT PRIMARY KEY,
                task_type TEXT NOT NULL,
                model_name TEXT NOT NULL,
                llm_source TEXT NOT NULL,
                response_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_complaints_cluster ON complaints(cluster_id);
            CREATE INDEX IF NOT EXISTS idx_complaints_loc ON complaints(district, block);
            CREATE INDEX IF NOT EXISTS idx_complaints_date ON complaints(created_date);
            """
        )

        # Safe incremental column migrations for existing databases
        migrations = [
            ("complaints", "source", "TEXT DEFAULT 'seed'"),
            ("recommendations", "rec_type", "TEXT DEFAULT 'General'"),
            ("officer_feedback", "rejection_reason", "TEXT DEFAULT ''"),
            ("users", "status", "TEXT NOT NULL DEFAULT 'active'"),
            ("users", "approved_by", "TEXT DEFAULT ''"),
            ("users", "approved_at", "TEXT DEFAULT ''"),
        ]
        for tbl, col, col_def in migrations:
            cols = [r[1] for r in cur.execute(f"PRAGMA table_info({tbl})").fetchall()]
            if col not in cols:
                cur.execute(f"ALTER TABLE {tbl} ADD COLUMN {col} {col_def}")


def log_audit(
    conn: sqlite3.Connection,
    actor: str,
    event_type: str,
    entity_type: str,
    entity_id: str,
    summary: str,
    details: str = "",
    username: str = "",
) -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    conn.execute(
        """
        INSERT INTO audit_log (timestamp, actor, username, event_type, entity_type, entity_id, summary, details)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (now, actor, username, event_type, entity_type, str(entity_id), summary, details),
    )
