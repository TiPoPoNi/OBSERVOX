"""Database Migration Runner.

Provides a robust, zero-dependency, reversible migration engine supporting
both SQLite and future SQL dialects without external dependencies like Alembic.
"""

from __future__ import annotations

import importlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from observox.config.logging_config import get_logger
from observox.database.connection import DatabaseEngine, SQLiteEngine, get_current_iso_timestamp

logger = get_logger("observox.database.migrations")

MIGRATIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at TEXT NOT NULL
);
"""


class MigrationRunner:
    """Manages schema migrations lifecycle."""

    def __init__(self, engine_or_path: DatabaseEngine | Path | str) -> None:
        if isinstance(engine_or_path, DatabaseEngine):
            self.engine = engine_or_path
        else:
            self.engine = SQLiteEngine(engine_or_path)

        self._ensure_migrations_table()

    def _ensure_migrations_table(self) -> None:
        """Create the schema_migrations ledger if not present."""
        with self.engine.connection() as conn:
            conn.execute(MIGRATIONS_TABLE_SQL)

    def get_applied_versions(self) -> List[int]:
        """Return sorted list of applied migration versions."""
        with self.engine.connection() as conn:
            cursor = conn.execute("SELECT version FROM schema_migrations ORDER BY version ASC;")
            return [row["version"] if isinstance(row, sqlite3.Row) else row[0] for row in cursor.fetchall()]

    def get_available_migrations(self) -> List[Dict[str, Any]]:
        """Discover migration modules dynamically from versions directory."""
        from observox.database.migrations.versions import (
            v001_initial_schema as m1,
            v002_phase8_extensions as m2,
            v003_v2_upgrades as m3,
        )

        migrations = [
            {"version": m1.VERSION, "name": m1.NAME, "module": m1},
            {"version": m2.VERSION, "name": m2.NAME, "module": m2},
            {"version": m3.VERSION, "name": m3.NAME, "module": m3},
        ]
        return sorted(migrations, key=lambda m: m["version"])

    def apply_all(self) -> List[int]:
        """Apply all pending migrations in ascending order."""
        applied = set(self.get_applied_versions())
        available = self.get_available_migrations()
        newly_applied = []

        with self.engine.connection() as conn:
            for mig in available:
                v = mig["version"]
                if v not in applied:
                    logger.info("Applying migration %03d: %s", v, mig["name"])
                    mig["module"].up(conn)
                    conn.execute(
                        "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?);",
                        (v, mig["name"], get_current_iso_timestamp()),
                    )
                    newly_applied.append(v)
                    logger.info("Successfully applied migration %03d", v)

        return newly_applied

    def rollback(self, target_version: int = 0) -> List[int]:
        """Rollback applied migrations down to (inclusive) target_version in descending order."""
        applied = self.get_applied_versions()
        available = {m["version"]: m for m in self.get_available_migrations()}
        rolled_back = []

        with self.engine.connection() as conn:
            for v in reversed(applied):
                if v > target_version:
                    mig = available.get(v)
                    if mig:
                        logger.warning("Rolling back migration %03d: %s", v, mig["name"])
                        mig["module"].down(conn)
                        conn.execute("DELETE FROM schema_migrations WHERE version = ?;", (v,))
                        rolled_back.append(v)

        return rolled_back

    def current_version(self) -> int:
        """Return the highest currently applied migration version, or 0 if none."""
        applied = self.get_applied_versions()
        return applied[-1] if applied else 0
