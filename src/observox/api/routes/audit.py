"""Audit log inquiry endpoints."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, Request

from observox.api.dependencies import get_current_user, get_db, require_roles
from observox.api.schemas.common import APIResponse, PaginatedResponse
from observox.database.repository import DatabaseManager

router = APIRouter(prefix="/api/v1/audit", tags=["Audit & Compliance"])


@router.get("", response_model=APIResponse[PaginatedResponse[Dict[str, Any]]])
def query_audit_events(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    actor_id: Optional[str] = Query(default=None),
    entity_type: Optional[str] = Query(default=None),
    event_type: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    db: DatabaseManager = Depends(get_db),
    current_user: Dict[str, Any] = Depends(require_roles(["admin", "auditor"])),
) -> APIResponse[PaginatedResponse[Dict[str, Any]]]:
    """Query audit trail records with filtering and pagination (restricted to Admins & Auditors)."""
    events = db.audit.query_events(
        limit=limit,
        offset=offset,
        actor_id=actor_id,
        entity_type=entity_type,
        event_type=event_type,
        status=status,
    )
    total = db.audit.count_events(
        actor_id=actor_id,
        entity_type=entity_type,
        event_type=event_type,
    )

    paginated = PaginatedResponse(
        items=events,
        total=total,
        limit=limit,
        offset=offset,
        has_more=(offset + len(events)) < total,
    )

    return APIResponse(
        status="success",
        data=paginated,
        correlation_id=getattr(request.state, "correlation_id", None),
    )

