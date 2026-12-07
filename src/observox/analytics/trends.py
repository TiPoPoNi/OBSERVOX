"""Cross-session longitudinal trends and overview metrics."""

from __future__ import annotations

from typing import Any, Dict
from observox.database.repository import DatabaseManager


def count_overview_stats(db: DatabaseManager) -> Dict[str, Any]:
    """Retrieve system overview statistics (total sessions, attendance records, average presence)."""
    return db.count_overview_stats()

