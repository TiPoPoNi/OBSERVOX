"""Audit Repository managing immutable audit event logging and access queries."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid

from observox.config.logging_config import get_logger
from observox.database.connection import get_current_iso_timestamp
from observox.database.repositories.base import BaseRepository

logger = get_logger("observox.database.repositories.audit")


class AuditRepository(BaseRepository):
    """Repository handling structured audit events for compliance, security, and traceability."""

    def log_event(
        self,
        event_type: str,
        entity_type: str,
        action: str,
        actor_id: str = "system",
        entity_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        status: str = "success",
        event_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record an immutable audit event."""
        e_id = event_id or f"aud-{uuid.uuid4().hex[:12]}"
        now = get_current_iso_timestamp()
        det_json = json.dumps(details or {})

        query = """
            INSERT INTO audit_events (
                id, timestamp, actor_id, event_type, entity_type, entity_id, action, details, ip_address, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        params = (e_id, now, actor_id, event_type, entity_type, entity_id, action, det_json, ip_address, status)
        self.execute(query, params)

        logger.info("Audit logged: %s by '%s' on %s/%s (%s)", event_type, actor_id, entity_type, entity_id, status)
        return {
            "id": e_id,
            "timestamp": now,
            "actor_id": actor_id,
            "event_type": event_type,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "action": action,
            "details": details or {},
            "ip_address": ip_address,
            "status": status,
        }

    def query_events(
        self,
        limit: int = 50,
        offset: int = 0,
        actor_id: Optional[str] = None,
        entity_type: Optional[str] = None,
        event_type: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Query audit log with pagination and filters."""
        conditions = []
        params: List[Any] = []

        if actor_id:
            conditions.append("actor_id = ?")
            params.append(actor_id)
        if entity_type:
            conditions.append("entity_type = ?")
            params.append(entity_type)
        if event_type:
            conditions.append("event_type = ?")
            params.append(event_type)
        if status:
            conditions.append("status = ?")
            params.append(status)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        query = f"SELECT * FROM audit_events {where_clause} ORDER BY timestamp DESC LIMIT ? OFFSET ?;"
        params.extend([limit, offset])

        rows = self.fetch_all(query, tuple(params))
        for r in rows:
            if "details" in r and isinstance(r["details"], str):
                try:
                    r["details"] = json.loads(r["details"])
                except Exception:
                    r["details"] = {}
        return rows

    def count_events(
        self,
        actor_id: Optional[str] = None,
        entity_type: Optional[str] = None,
        event_type: Optional[str] = None,
    ) -> int:
        """Count total audit events matching filters."""
        conditions = []
        params: List[Any] = []

        if actor_id:
            conditions.append("actor_id = ?")
            params.append(actor_id)
        if entity_type:
            conditions.append("entity_type = ?")
            params.append(entity_type)
        if event_type:
            conditions.append("event_type = ?")
            params.append(event_type)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        query = f"SELECT COUNT(*) as count FROM audit_events {where_clause};"
        row = self.fetch_one(query, tuple(params))
        return int(row["count"]) if row else 0

