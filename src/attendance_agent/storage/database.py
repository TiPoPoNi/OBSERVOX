"""Local SQLite database management module.

Backward-compatibility shim re-exporting persistence functions and DatabaseManager from observox.database.
"""

from __future__ import annotations

from observox.database.connection import get_connection, get_current_iso_timestamp
from observox.database.models import init_db
from observox.database.repository import DatabaseManager

__all__ = [
    "get_connection",
    "get_current_iso_timestamp",
    "init_db",
    "DatabaseManager",
]
