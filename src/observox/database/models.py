"""Database table schemas, index definitions, and migration logic."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from observox.config.logging_config import get_logger
from observox.database.connection import get_connection

logger = get_logger("observox.database.schema")

SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS sessions (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT,
        duration_seconds REAL DEFAULT 0.0,
        status TEXT NOT NULL DEFAULT 'created',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS participants (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        track_id INTEGER NOT NULL,
        roster_name TEXT,
        student_id TEXT,
        notes TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
        UNIQUE(session_id, track_id)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS attendance_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        participant_id INTEGER,
        track_id INTEGER NOT NULL,
        status TEXT NOT NULL,
        first_seen REAL,
        last_seen REAL,
        presence_duration_seconds REAL DEFAULT 0.0,
        presence_percentage REAL DEFAULT 0.0,
        detection_intervals INTEGER DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
        FOREIGN KEY (participant_id) REFERENCES participants(id) ON DELETE SET NULL,
        UNIQUE(session_id, track_id)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS tracking_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        track_id INTEGER NOT NULL,
        timestamp REAL NOT NULL,
        bbox_x REAL NOT NULL,
        bbox_y REAL NOT NULL,
        bbox_w REAL NOT NULL,
        bbox_h REAL NOT NULL,
        confidence REAL NOT NULL,
        status TEXT NOT NULL DEFAULT 'active',
        FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS audio_metrics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        timestamp REAL NOT NULL,
        window_start REAL NOT NULL,
        window_end REAL NOT NULL,
        rms_energy REAL NOT NULL,
        zero_crossing_rate REAL NOT NULL,
        activity_detected INTEGER NOT NULL,
        noise_level TEXT NOT NULL,
        FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS fusion_scores (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        window_start REAL NOT NULL,
        window_end REAL NOT NULL,
        visual_presence REAL NOT NULL,
        audio_activity REAL NOT NULL,
        movement_level REAL NOT NULL,
        activity_score REAL NOT NULL,
        confidence REAL NOT NULL,
        label TEXT NOT NULL,
        FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS recommendations (
        id TEXT PRIMARY KEY,
        session_id TEXT NOT NULL,
        timestamp REAL NOT NULL,
        condition TEXT NOT NULL,
        explanation TEXT NOT NULL,
        suggestion TEXT NOT NULL,
        confidence TEXT NOT NULL,
        rule_source TEXT NOT NULL,
        priority TEXT DEFAULT 'Medium',
        supporting_metrics TEXT DEFAULT '{}',
        FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
    );
    """,
    # B-Tree Indexes for efficient queries
    "CREATE INDEX IF NOT EXISTS idx_tracking_session_track ON tracking_events(session_id, track_id);",
    "CREATE INDEX IF NOT EXISTS idx_attendance_session ON attendance_records(session_id);",
    "CREATE INDEX IF NOT EXISTS idx_audio_session ON audio_metrics(session_id);",
    "CREATE INDEX IF NOT EXISTS idx_fusion_session ON fusion_scores(session_id);",
    "CREATE INDEX IF NOT EXISTS idx_recommendations_session ON recommendations(session_id);",
]


def init_db(db_path: Path | str) -> None:
    """Initialize database schema and apply migrations if tables do not exist.

    Args:
        db_path: Target SQLite database file path.
    """
    logger.info("Initializing SQLite database at %s via MigrationRunner", db_path)
    from observox.database.migrations.runner import MigrationRunner

    runner = MigrationRunner(db_path)
    runner.apply_all()
    logger.info("Database schema initialized and migrated successfully to version %d.", runner.current_version())

