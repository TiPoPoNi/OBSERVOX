"""Session lifecycle and retrieval endpoints."""

from __future__ import annotations

import uuid
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, Query, Request

from observox.api.dependencies import get_current_user, get_db, require_roles
from observox.api.schemas.common import APIResponse, PaginatedResponse
from observox.api.schemas.session import SessionCloseIn, SessionCreateIn, SessionOut, SessionUpdateStatusIn
from observox.core.exceptions.base import ConflictError, NotFoundError
from observox.database.connection import get_current_iso_timestamp
from observox.database.repository import DatabaseManager

router = APIRouter(prefix="/api/v1/sessions", tags=["Sessions"])


@router.post("", response_model=APIResponse[SessionOut], status_code=201)
def create_session(
    payload: SessionCreateIn,
    request: Request,
    db: DatabaseManager = Depends(get_db),
    current_user: Dict[str, Any] = Depends(require_roles(["admin", "instructor"])),
) -> APIResponse[SessionOut]:
    """Create a new classroom observation session."""
    session_id = payload.session_id or f"session-{get_current_iso_timestamp()[:10].replace('-', '')}-{uuid.uuid4().hex[:8]}"
    existing = db.sessions.get_session(session_id)
    if existing:
        raise ConflictError(f"Session '{session_id}' already exists.")

    owner_id = payload.owner_id or current_user.get("id", "guest_instructor")
    created = db.sessions.create_session(
        session_id=session_id,
        title=payload.title,
        session_type=payload.session_type,
        owner_id=owner_id,
        settings=payload.settings,
    )

    # Log audit event
    db.audit.log_event(
        event_type="session_created",
        entity_type="session",
        entity_id=session_id,
        actor_id=owner_id,
        action="create",
        details={"title": payload.title, "type": payload.session_type},
    )

    return APIResponse(
        status="success",
        data=SessionOut(**created),
        correlation_id=getattr(request.state, "correlation_id", None),
    )


@router.get("", response_model=APIResponse[PaginatedResponse[SessionOut]])
def list_sessions(
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status: Optional[str] = Query(default=None),
    session_type: Optional[str] = Query(default=None),
    owner_id: Optional[str] = Query(default=None),
    db: DatabaseManager = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> APIResponse[PaginatedResponse[SessionOut]]:
    """List sessions with pagination and filters."""
    items_raw = db.sessions.list_sessions(
        limit=limit,
        offset=offset,
        status=status,
        session_type=session_type,
        owner_id=owner_id,
    )
    total = db.sessions.count_sessions(
        status=status,
        session_type=session_type,
        owner_id=owner_id,
    )

    items = [SessionOut(**item) for item in items_raw]
    paginated = PaginatedResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        has_more=(offset + len(items)) < total,
    )

    return APIResponse(
        status="success",
        data=paginated,
        correlation_id=getattr(request.state, "correlation_id", None),
    )


@router.get("/{session_id}", response_model=APIResponse[SessionOut])
def get_session(
    session_id: str,
    request: Request,
    db: DatabaseManager = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> APIResponse[SessionOut]:
    """Retrieve full details of a specific session."""
    session = db.sessions.get_session(session_id)
    if not session:
        raise NotFoundError(f"Session '{session_id}' not found.")

    return APIResponse(
        status="success",
        data=SessionOut(**session),
        correlation_id=getattr(request.state, "correlation_id", None),
    )


@router.patch("/{session_id}/status", response_model=APIResponse[SessionOut])
def update_session_status(
    session_id: str,
    payload: SessionUpdateStatusIn,
    request: Request,
    db: DatabaseManager = Depends(get_db),
    current_user: Dict[str, Any] = Depends(require_roles(["admin", "instructor"])),
) -> APIResponse[SessionOut]:
    """Update active status of a session."""
    session = db.sessions.get_session(session_id)
    if not session:
        raise NotFoundError(f"Session '{session_id}' not found.")

    db.sessions.update_session_status(
        session_id=session_id,
        status=payload.status,
        duration_seconds=payload.duration_seconds,
    )
    updated = db.sessions.get_session(session_id)
    return APIResponse(
        status="success",
        data=SessionOut(**updated),
        correlation_id=getattr(request.state, "correlation_id", None),
    )


@router.post("/{session_id}/close", response_model=APIResponse[SessionOut])
def close_session(
    session_id: str,
    payload: SessionCloseIn,
    request: Request,
    db: DatabaseManager = Depends(get_db),
    current_user: Dict[str, Any] = Depends(require_roles(["admin", "instructor"])),
) -> APIResponse[SessionOut]:
    """Safely close and finalize an active session."""
    closed = db.sessions.close_session(
        session_id=session_id,
        end_time=payload.end_time,
        duration_seconds=payload.duration_seconds,
        notes=payload.notes,
    )
    if not closed:
        raise NotFoundError(f"Session '{session_id}' not found.")

    db.audit.log_event(
        event_type="session_closed",
        entity_type="session",
        entity_id=session_id,
        actor_id=current_user.get("id", "guest_instructor"),
        action="close",
        details={"duration_seconds": closed.get("duration_seconds")},
    )

    return APIResponse(
        status="success",
        data=SessionOut(**closed),
        correlation_id=getattr(request.state, "correlation_id", None),
    )


@router.delete("/{session_id}", response_model=APIResponse[Dict[str, Any]])
def delete_session(
    session_id: str,
    request: Request,
    db: DatabaseManager = Depends(get_db),
    current_user: Dict[str, Any] = Depends(require_roles(["admin"])),
) -> APIResponse[Dict[str, Any]]:
    """Permanently delete a session and all associated observational data (GDPR/FERPA right to be forgotten)."""
    session = db.sessions.get_session(session_id)
    if not session:
        raise NotFoundError(f"Session '{session_id}' not found.")

    deleted = db.delete_session(session_id)
    db.audit.log_event(
        event_type="session_deleted",
        entity_type="session",
        entity_id=session_id,
        actor_id=current_user.get("id", "admin"),
        action="delete",
        details={"session_id": session_id, "title": session.get("title")},
    )

    return APIResponse(
        status="success",
        data={"session_id": session_id, "deleted": deleted},
        correlation_id=getattr(request.state, "correlation_id", None),
    )
