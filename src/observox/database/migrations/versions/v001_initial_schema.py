"""Migration 001: Initial Core Schema (Sessions, Attendance, Audio, Vision, Fusion, Recommendations)."""

from __future__ import annotations

import sqlite3

VERSION = 1
NAME = "001_initial_schema"

CORE_TABLES_SQL = """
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

CREATE INDEX IF NOT EXISTS idx_tracking_session_track ON tracking_events(session_id, track_id);
CREATE INDEX IF NOT EXISTS idx_attendance_session ON attendance_records(session_id);
CREATE INDEX IF NOT EXISTS idx_audio_session ON audio_metrics(session_id);
CREATE INDEX IF NOT EXISTS idx_fusion_session ON fusion_scores(session_id);
CREATE INDEX IF NOT EXISTS idx_recommendations_session ON recommendations(session_id);
"""


def up(conn: sqlite3.Connection) -> None:
    """Apply migration."""
    conn.executescript(CORE_TABLES_SQL)


def down(conn: sqlite3.Connection) -> None:
    """Revert migration."""
    drop_sql = """
    DROP TABLE IF EXISTS recommendations;
    DROP TABLE IF EXISTS fusion_scores;
    DROP TABLE IF EXISTS audio_metrics;
    DROP TABLE IF EXISTS tracking_events;
    DROP TABLE IF EXISTS attendance_records;
    DROP TABLE IF EXISTS participants;
    DROP TABLE IF EXISTS sessions;
    """
    conn.executescript(drop_sql)

