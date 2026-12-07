"""Migration 003: Version 2.0 Extensions (Session Subject/Demo Separation, Attendance Corrections, Settings Persistence)."""

from __future__ import annotations

import sqlite3

VERSION = 3
NAME = "003_v2_upgrades"

V3_TABLES_SQL = """
-- Immutable audit log of manual attendance confirmations and corrections
CREATE TABLE IF NOT EXISTS attendance_corrections (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    track_id INTEGER NOT NULL,
    previous_status TEXT,
    new_status TEXT NOT NULL,
    reason TEXT NOT NULL,
    corrected_by TEXT NOT NULL DEFAULT 'instructor',
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_corrections_session ON attendance_corrections(session_id, created_at);

-- Persisted runtime application settings and reset capability
CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def up(conn: sqlite3.Connection) -> None:
    """Apply migration v003 non-destructively."""
    # 1. Extend sessions with subject & is_demo isolation flag
    sess_cols = {
        row["name"] if isinstance(row, sqlite3.Row) else row[1]
        for row in conn.execute("PRAGMA table_info(sessions);").fetchall()
    }
    for col_name, col_type, default_val in [
        ("subject", "TEXT", "'General'"),
        ("is_demo", "INTEGER", "0"),
    ]:
        if col_name not in sess_cols:
            try:
                conn.execute(f"ALTER TABLE sessions ADD COLUMN {col_name} {col_type} DEFAULT {default_val};")
            except sqlite3.OperationalError:
                pass

    # 2. Extend attendance_records with explicit teacher confirmation tracking
    att_cols = {
        row["name"] if isinstance(row, sqlite3.Row) else row[1]
        for row in conn.execute("PRAGMA table_info(attendance_records);").fetchall()
    }
    for col_name, col_type, default_val in [
        ("is_confirmed", "INTEGER", "0"),
        ("confirmed_by", "TEXT", "NULL"),
        ("confirmed_at", "TEXT", "NULL"),
    ]:
        if col_name not in att_cols:
            try:
                conn.execute(
                    f"ALTER TABLE attendance_records ADD COLUMN {col_name} {col_type} DEFAULT {default_val};"
                )
            except sqlite3.OperationalError:
                pass

    # 3. Indexes & new v2.0 tables
    try:
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_is_demo ON sessions(is_demo, created_at);")
    except sqlite3.OperationalError:
        pass

    conn.executescript(V3_TABLES_SQL)


def down(conn: sqlite3.Connection) -> None:
    """Revert v003 extension tables."""
    conn.executescript(
        """
        DROP TABLE IF EXISTS app_settings;
        DROP TABLE IF EXISTS attendance_corrections;
        """
    )
