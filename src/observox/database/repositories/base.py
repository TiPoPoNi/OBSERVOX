"""Base Repository providing common query execution, parameter binding, and error mapping."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from observox.config.logging_config import get_logger
from observox.database.connection import get_connection

logger = get_logger("observox.database.repository")


class BaseRepository:
    """Base class providing transactional database helpers."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)

    def fetch_one(self, query: str, params: tuple = ()) -> Optional[Dict[str, Any]]:
        """Execute a query and fetch a single row as a dictionary."""
        with get_connection(self.db_path) as conn:
            cursor = conn.execute(query, params)
            row = cursor.fetchone()
            return dict(row) if row else None

    def fetch_all(self, query: str, params: tuple = ()) -> List[Dict[str, Any]]:
        """Execute a query and fetch all rows as a list of dictionaries."""
        with get_connection(self.db_path) as conn:
            cursor = conn.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def execute(self, query: str, params: tuple = ()) -> int:
        """Execute an INSERT/UPDATE/DELETE query and return affected rows or lastrowid."""
        with get_connection(self.db_path) as conn:
            cursor = conn.execute(query, params)
            return cursor.lastrowid if cursor.lastrowid else cursor.rowcount

    def execute_batch(self, query: str, seq_of_params: List[tuple]) -> int:
        """Execute a batch query with executemany."""
        with get_connection(self.db_path) as conn:
            cursor = conn.executemany(query, seq_of_params)
            return cursor.rowcount

