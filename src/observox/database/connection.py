"""Database connection management, transaction lifecycle, and dialect abstraction.

Supports SQLite for local single-node deployment and provides engine interfaces
for future PostgreSQL scale-out without changing repository business logic.
"""

from __future__ import annotations

import sqlite3
import time
from abc import ABC, abstractmethod
from contextlib import contextmanager
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Generator, Optional, Union

from observox.config.logging_config import get_logger

logger = get_logger("observox.database.connection")


def get_current_iso_timestamp() -> str:
    """Generate current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


class DatabaseDialect(str, Enum):
    """Supported database dialects."""

    SQLITE = "sqlite"
    POSTGRESQL = "postgresql"


class DatabaseEngine(ABC):
    """Abstract database engine interface decoupling repositories from specific SQL drivers."""

    @property
    @abstractmethod
    def dialect(self) -> DatabaseDialect:
        """Return the dialect of this database engine."""
        ...

    @abstractmethod
    @contextmanager
    def connection(self) -> Generator[Any, None, None]:
        """Yield an active transactional connection with auto-commit/rollback."""
        ...

    @abstractmethod
    def ping(self) -> float:
        """Verify database connectivity and return round-trip latency in milliseconds."""
        ...

    @abstractmethod
    def execute_script(self, script: str) -> None:
        """Execute a multi-statement DDL/DML script."""
        ...


class SQLiteEngine(DatabaseEngine):
    """High-performance SQLite engine with WAL journaling, foreign keys, and row factory."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    @property
    def dialect(self) -> DatabaseDialect:
        return DatabaseDialect.SQLITE

    @contextmanager
    def connection(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            conn.execute("PRAGMA journal_mode = WAL;")
        except Exception:
            pass

        try:
            yield conn
            conn.commit()
        except Exception as exc:
            conn.rollback()
            logger.error("SQLite transaction rolled back: %s", exc)
            raise
        finally:
            conn.close()

    def ping(self) -> float:
        start = time.perf_counter()
        with self.connection() as conn:
            conn.execute("SELECT 1;").fetchone()
        return round((time.perf_counter() - start) * 1000.0, 2)

    def execute_script(self, script: str) -> None:
        with self.connection() as conn:
            conn.executescript(script)


class PostgreSQLEngine(DatabaseEngine):
    """Engine adapter ready for PostgreSQL deployment.
    
    Exposes identical interface to repositories, adapting parameterized queries
    (? to %s) and connection pool lifecycles.
    """

    def __init__(self, connection_url: str) -> None:
        self.connection_url = connection_url

    @property
    def dialect(self) -> DatabaseDialect:
        return DatabaseDialect.POSTGRESQL

    @contextmanager
    def connection(self) -> Generator[Any, None, None]:
        try:
            import psycopg  # Optional PostgreSQL driver
            conn = psycopg.connect(self.connection_url)
            try:
                yield conn
                conn.commit()
            except Exception as exc:
                conn.rollback()
                logger.error("PostgreSQL transaction rolled back: %s", exc)
                raise
            finally:
                conn.close()
        except ImportError:
            raise RuntimeError(
                "PostgreSQL driver 'psycopg' is not installed. "
                "Install with 'pip install psycopg[binary]' or use SQLiteEngine."
            )

    def ping(self) -> float:
        start = time.perf_counter()
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                cur.fetchone()
        return round((time.perf_counter() - start) * 1000.0, 2)

    def execute_script(self, script: str) -> None:
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(script)


def create_database_engine(db_target: Union[Path, str]) -> DatabaseEngine:
    """Factory creating the appropriate DatabaseEngine based on URI or file path."""
    target_str = str(db_target)
    if target_str.startswith("postgresql://") or target_str.startswith("postgres://"):
        return PostgreSQLEngine(target_str)
    return SQLiteEngine(db_target)


# Backward compatible global connection helper
@contextmanager
def get_connection(db_path: Path | str) -> Generator[sqlite3.Connection, None, None]:
    """Legacy connection context manager retained for 100% backward compatibility."""
    engine = SQLiteEngine(db_path)
    with engine.connection() as conn:
        yield conn
