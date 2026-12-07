"""Smoke and integration tests for OBSERVOX utility and verification CLI scripts."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from observox.config.settings import PROJECT_ROOT
from observox.database.repository import DatabaseManager


def test_generate_demo_script_populates_isolated_db(tmp_path: Path) -> None:
    """scripts/generate_demo.py populates requested synthetic sessions cleanly into env-bound DB."""
    target_db = tmp_path / "script_demo.db"
    env = os.environ.copy()
    env["OBSERVOX_DATABASE_PATH"] = str(target_db)
    env["DATABASE_PATH"] = str(target_db)

    res = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "scripts" / "generate_demo.py"), "--count", "2"],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert res.returncode == 0, res.stdout + "\n" + res.stderr
    db = DatabaseManager(target_db)
    sessions = db.list_sessions()
    assert len(sessions) == 2
    assert all(s.get("is_demo") == 1 for s in sessions)


def test_verify_installation_script_runs_cleanly(tmp_path: Path) -> None:
    """scripts/verify_installation.py completes cleanly without crashing."""
    env = os.environ.copy()
    env["OBSERVOX_DATABASE_PATH"] = str(tmp_path / "verify_install.db")
    env["DATABASE_PATH"] = str(tmp_path / "verify_install.db")

    res = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "scripts" / "verify_installation.py")],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert res.returncode == 0, res.stdout + "\n" + res.stderr
    assert "Database ping" in res.stdout
