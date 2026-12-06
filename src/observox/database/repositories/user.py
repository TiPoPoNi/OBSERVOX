"""User Repository managing credentials, user profiles, and roles for authentication preparation."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid

from observox.config.logging_config import get_logger
from observox.database.connection import get_current_iso_timestamp
from observox.database.repositories.base import BaseRepository

logger = get_logger("observox.database.repositories.user")


class UserRepository(BaseRepository):
    """Repository handling user accounts, credentials, and role assignments."""

    def create_user(
        self,
        username: str,
        email: str,
        password_hash: str,
        full_name: Optional[str] = None,
        role: str = "instructor",
        is_active: bool = True,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a new user account."""
        u_id = user_id or f"usr-{uuid.uuid4().hex[:12]}"
        now = get_current_iso_timestamp()

        query = """
            INSERT INTO users (id, username, email, password_hash, full_name, role, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        params = (u_id, username.strip().lower(), email.strip().lower(), password_hash, full_name, role, 1 if is_active else 0, now, now)
        self.execute(query, params)

        logger.info("Created user %s ('%s', role='%s')", u_id, username, role)
        return {
            "id": u_id,
            "username": username.strip().lower(),
            "email": email.strip().lower(),
            "full_name": full_name,
            "role": role,
            "is_active": is_active,
            "created_at": now,
            "updated_at": now,
        }

    def get_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a user by ID."""
        query = "SELECT * FROM users WHERE id = ?;"
        return self.fetch_one(query, (user_id,))

    def get_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Retrieve a user by username."""
        query = "SELECT * FROM users WHERE username = ?;"
        return self.fetch_one(query, (username.strip().lower(),))

    def get_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Retrieve a user by email address."""
        query = "SELECT * FROM users WHERE email = ?;"
        return self.fetch_one(query, (email.strip().lower(),))

    def list_users(self, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        """List users with pagination."""
        query = "SELECT id, username, email, full_name, role, is_active, created_at, updated_at FROM users ORDER BY created_at DESC LIMIT ? OFFSET ?;"
        return self.fetch_all(query, (limit, offset))

    def count_users(self) -> int:
        """Count total registered users."""
        row = self.fetch_one("SELECT COUNT(*) as count FROM users;")
        return int(row["count"]) if row else 0

    def update_user_status(self, user_id: str, is_active: bool) -> bool:
        """Update active status of a user."""
        now = get_current_iso_timestamp()
        query = "UPDATE users SET is_active = ?, updated_at = ? WHERE id = ?;"
        return self.execute(query, (1 if is_active else 0, now, user_id)) > 0

    def update_user_role(self, user_id: str, new_role: str) -> bool:
        """Update role of a user."""
        now = get_current_iso_timestamp()
        query = "UPDATE users SET role = ?, updated_at = ? WHERE id = ?;"
        return self.execute(query, (new_role, now, user_id)) > 0

