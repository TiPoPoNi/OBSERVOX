"""Unit and integration tests for Database Migrations Runner (Phase 8).

Validates:
1. Migration discovery and ascending order.
2. Initial schema application (version 1) and extensions (version 2).
3. Idempotent re-runs without errors.
4. Clean rollback of migrations in descending order.
5. Non-destructive migration over pre-existing databases with historical data.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
import pytest

from observox.database.connection import SQLiteEngine, get_connection
from observox.database.migrations.runner import MigrationRunner


def test_migrations_initial_and_extension_apply(tmp_path: Path) -> None:
    """Verify applying migrations sets version to 2 and creates all required tables."""
    db_file = tmp_path / "migrate_test.db"
    runner = MigrationRunner(db_file)

    assert runner.current_version() == 0
    applied = runner.apply_all()
    assert applied == [1, 2]
    assert runner.current_version() == 2

    # Verify tables created
    with get_connection(db_file) as conn:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
        }
        assert "sessions" in tables
        assert "attendance_records" in tables
        assert "users" in tables
        assert "instructor_feedback" in tables
        assert "model_metadata" in tables
        assert "audit_events" in tables
        assert "schema_migrations" in tables


def test_migrations_idempotency(tmp_path: Path) -> None:
    """Verify running apply_all twice is a safe no-op on the second call."""
    db_file = tmp_path / "idempotent_test.db"
    runner = MigrationRunner(db_file)

    first_run = runner.apply_all()
    assert first_run == [1, 2]

    second_run = runner.apply_all()
    assert second_run == []
    assert runner.current_version() == 2


def test_migrations_rollback_and_reapply(tmp_path: Path) -> None:
    """Verify rollback down to version 1 and version 0."""
    db_file = tmp_path / "rollback_test.db"
    runner = MigrationRunner(db_file)
    runner.apply_all()
    assert runner.current_version() == 2

    # Rollback to version 1
    rolled_back = runner.rollback(target_version=1)
    assert rolled_back == [2]
    assert runner.current_version() == 1

    with get_connection(db_file) as conn:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
        }
        assert "sessions" in tables
        assert "users" not in tables

    # Rollback to version 0
    rolled_back_all = runner.rollback(target_version=0)
    assert rolled_back_all == [1]
    assert runner.current_version() == 0

    # Reapply cleanly
    reapplied = runner.apply_all()
    assert reapplied == [1, 2]
    assert runner.current_version() == 2


def test_non_destructive_migration_on_existing_database(tmp_path: Path) -> None:
    """Verify migration runner safely upgrades an existing SQLite database with data."""
    db_file = tmp_path / "existing_legacy.db"

    # Manually create legacy v1 table and insert a row
    with sqlite3.connect(str(db_file)) as conn:
        conn.execute("""
            CREATE TABLE sessions (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT,
                duration_seconds REAL DEFAULT 0.0,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)
        conn.execute("""
            INSERT INTO sessions VALUES (
                'sess-legacy-01', 'Legacy Lecture', '2026-11-01T10:00:00Z', NULL, 0.0, 'completed', '2026-11-01T10:00:00Z', '2026-11-01T10:00:00Z'
            );
        """)
        conn.commit()

    # Now run migrations
    runner = MigrationRunner(db_file)
    runner.apply_all()
    assert runner.current_version() == 2

    # Verify data is preserved and new columns are added with defaults
    with get_connection(db_file) as conn:
        row = conn.execute("SELECT * FROM sessions WHERE id = 'sess-legacy-01';").fetchone()
        assert row["title"] == "Legacy Lecture"
        assert row["session_type"] == "lecture"
        assert row["owner_id"] == "guest_instructor"

