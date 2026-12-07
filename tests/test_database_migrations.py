"""Unit and integration tests for Database Migrations Runner (v001, v002, v003)."""

from __future__ import annotations

from pathlib import Path
import sqlite3
import pytest

from observox.database.connection import get_connection
from observox.database.migrations.runner import MigrationRunner
from observox.database.repository import DatabaseManager


def test_migrations_initial_and_extension_apply(tmp_path: Path) -> None:
    """Verify applying migrations sets version to 3 and creates all required tables."""
    db_file = tmp_path / "migrate_test.db"
    runner = MigrationRunner(db_file)

    assert runner.current_version() == 0
    applied = runner.apply_all()
    assert applied == [1, 2, 3]
    assert runner.current_version() == 3

    with get_connection(db_file) as conn:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
        }
        assert "sessions" in tables
        assert "attendance_records" in tables
        assert "attendance_corrections" in tables
        assert "app_settings" in tables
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
    assert first_run == [1, 2, 3]

    second_run = runner.apply_all()
    assert second_run == []
    assert runner.current_version() == 3


def test_migrations_rollback_and_reapply(tmp_path: Path) -> None:
    """Verify rollback down to version 2, 1, and 0 and clean reapply."""
    db_file = tmp_path / "rollback_test.db"
    runner = MigrationRunner(db_file)
    runner.apply_all()
    assert runner.current_version() == 3

    # Rollback to version 2
    rolled_v2 = runner.rollback(target_version=2)
    assert rolled_v2 == [3]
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
        assert "attendance_corrections" not in tables

    # Rollback to version 0
    rolled_back_all = runner.rollback(target_version=0)
    assert rolled_back_all == [1]
    assert runner.current_version() == 0

    # Reapply cleanly
    reapplied = runner.apply_all()
    assert reapplied == [1, 2, 3]
    assert runner.current_version() == 3


def test_non_destructive_migration_on_existing_database(tmp_path: Path) -> None:
    """Verify migration runner safely upgrades an existing SQLite database with data."""
    db_file = tmp_path / "existing_legacy.db"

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

    runner = MigrationRunner(db_file)
    runner.apply_all()
    assert runner.current_version() == 3

    with get_connection(db_file) as conn:
        row = conn.execute("SELECT * FROM sessions WHERE id = 'sess-legacy-01';").fetchone()
        assert row["title"] == "Legacy Lecture"
        assert row["session_type"] == "lecture"
        assert row["owner_id"] == "guest_instructor"
        assert row["subject"] == "General"
        assert row["is_demo"] == 0


def test_attendance_correction_workflow_and_history(tmp_path: Path) -> None:
    """Verify confirming/correcting attendance updates confirmation status and records immutable audit trail."""
    db_file = tmp_path / "corrections_test.db"
    db = DatabaseManager(db_file)

    db.create_session("sess-corr-01", "Corrections Lecture", subject="CS-101", is_demo=False)
    db.record_attendance(
        session_id="sess-corr-01",
        track_id=1,
        status="Insufficient Presence",
        first_seen=0.0,
        last_seen=45.0,
        presence_duration_seconds=45.0,
        presence_percentage=45.0,
        detection_intervals=9,
    )

    corr = db.confirm_or_correct_attendance(
        session_id="sess-corr-01",
        track_id=1,
        new_status="Confirmed Present",
        reason="Student seated out of camera FOV during second half",
        corrected_by="Prof. Rivera",
    )
    assert corr["previous_status"] == "Insufficient Presence"
    assert corr["new_status"] == "Confirmed Present"

    records = db.get_attendance_records("sess-corr-01")
    assert len(records) == 1
    assert records[0]["status"] == "Confirmed Present"
    assert records[0]["is_confirmed"] == 1
    assert records[0]["confirmed_by"] == "Prof. Rivera"

    history = db.get_attendance_corrections("sess-corr-01")
    assert len(history) == 1
    assert history[0]["reason"] == "Student seated out of camera FOV during second half"
