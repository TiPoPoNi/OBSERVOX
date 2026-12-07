"""Migration 002: Phase 8 Enterprise Extensions (Users, Feedback, Audit Events, Model Metadata, Session Ownership)."""

from __future__ import annotations

import sqlite3

VERSION = 2
NAME = "002_phase8_extensions"

EXTENSION_TABLES_SQL = """
-- Users table for authentication preparation & RBAC
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT,
    role TEXT NOT NULL DEFAULT 'instructor', -- 'admin', 'instructor', 'auditor'
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);

-- Dedicated table for instructor recommendation feedback loop
CREATE TABLE IF NOT EXISTS instructor_feedback (
    id TEXT PRIMARY KEY,
    recommendation_id TEXT,
    session_id TEXT NOT NULL,
    user_id TEXT,
    action TEXT NOT NULL, -- 'accept', 'dismiss', 'mark_useful', 'mark_irrelevant'
    rating INTEGER, -- 1-5 optional rating
    comment TEXT,
    rule_name TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (recommendation_id) REFERENCES recommendations(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_feedback_session ON instructor_feedback(session_id);
CREATE INDEX IF NOT EXISTS idx_feedback_rec ON instructor_feedback(recommendation_id);

-- Machine Learning Model Metadata & Version Registry
CREATE TABLE IF NOT EXISTS model_metadata (
    id TEXT PRIMARY KEY,
    model_name TEXT NOT NULL,
    model_type TEXT NOT NULL, -- 'classifier', 'anomaly_detector', 'vad', 'detector'
    version TEXT NOT NULL,
    hyperparameters TEXT DEFAULT '{}',
    metrics TEXT DEFAULT '{}',
    artifact_path TEXT,
    is_active INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    UNIQUE(model_name, version)
);
CREATE INDEX IF NOT EXISTS idx_model_active ON model_metadata(is_active, model_type);

-- Structured Audit Trail for security, access logging, and lifecycle events
CREATE TABLE IF NOT EXISTS audit_events (
    id TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    actor_id TEXT NOT NULL, -- user_id or 'system' or 'guest_instructor'
    event_type TEXT NOT NULL, -- 'session_created', 'session_closed', 'user_login', 'data_export'
    entity_type TEXT NOT NULL, -- 'session', 'user', 'attendance', 'recommendation'
    entity_id TEXT,
    action TEXT NOT NULL,
    details TEXT DEFAULT '{}',
    ip_address TEXT,
    status TEXT NOT NULL DEFAULT 'success' -- 'success', 'failure'
);
CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_events(entity_type, entity_id);
CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_events(timestamp);
CREATE INDEX IF NOT EXISTS idx_audit_actor ON audit_events(actor_id);
"""


def up(conn: sqlite3.Connection) -> None:
    """Apply migration non-destructively."""
    # 1. Non-destructively add Phase 8 columns to sessions table if not already present
    cursor = conn.execute("PRAGMA table_info(sessions);")
    existing_cols = {row["name"] if isinstance(row, sqlite3.Row) else row[1] for row in cursor.fetchall()}

    columns_to_add = [
        ("session_type", "TEXT", "'lecture'"),
        ("owner_id", "TEXT", "'guest_instructor'"),
        ("settings_json", "TEXT", "'{}'"),
    ]

    for col_name, col_type, default_val in columns_to_add:
        if col_name not in existing_cols:
            try:
                conn.execute(f"ALTER TABLE sessions ADD COLUMN {col_name} {col_type} DEFAULT {default_val};")
            except sqlite3.OperationalError:
                pass

    # 2. Create additional indexes on sessions
    try:
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_status_created ON sessions(status, created_at);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_owner ON sessions(owner_id);")
    except Exception:
        pass

    # 3. Create extension tables
    conn.executescript(EXTENSION_TABLES_SQL)


def down(conn: sqlite3.Connection) -> None:
    """Revert migration."""
    drop_sql = """
    DROP TABLE IF EXISTS audit_events;
    DROP TABLE IF EXISTS model_metadata;
    DROP TABLE IF EXISTS instructor_feedback;
    DROP TABLE IF EXISTS users;
    """
    conn.executescript(drop_sql)

