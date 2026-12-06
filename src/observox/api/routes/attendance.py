"""Attendance and participant roster mapping endpoints."""

from __future__ import annotations

from typing import Any, Dict
from fastapi import APIRouter, Depends, Request

from observox.api.dependencies import get_current_user, get_db, require_roles
from observox.api.schemas.attendance import AttendanceRecordOut, AttendanceSummaryOut, ParticipantMapIn
from observox.api.schemas.common import APIResponse
from observox.core.exceptions.base import NotFoundError
from observox.database.repository import DatabaseManager

router = APIRouter(prefix="/api/v1/sessions/{session_id}", tags=["Attendance & Roster"])


@router.get("/attendance", response_model=APIResponse[AttendanceSummaryOut])
def get_attendance_summary(
    session_id: str,
    request: Request,
    db: DatabaseManager = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> APIResponse[AttendanceSummaryOut]:
    """Retrieve full attendance summary and individual participant records."""
    session = db.sessions.get_session(session_id)
    if not session:
        raise NotFoundError(f"Session '{session_id}' not found.")

    summary = db.attendance.get_attendance_summary(session_id)
    records_out = [AttendanceRecordOut(**r) for r in summary["records"]]
    data = AttendanceSummaryOut(
        session_id=session_id,
        total_participants=summary["total_participants"],
        present_count=summary["present_count"],
        insufficient_count=summary["insufficient_count"],
        pending_count=summary["pending_count"],
        average_presence_percentage=summary["average_presence_percentage"],
        records=records_out,
    )

    return APIResponse(
        status="success",
        data=data,
        correlation_id=getattr(request.state, "correlation_id", None),
    )


@router.post("/roster", response_model=APIResponse[Dict[str, Any]], status_code=201)
def map_roster_participant(
    session_id: str,
    payload: ParticipantMapIn,
    request: Request,
    db: DatabaseManager = Depends(get_db),
    current_user: Dict[str, Any] = Depends(require_roles(["admin", "instructor"])),
) -> APIResponse[Dict[str, Any]]:
    """Map an anonymous vision track ID to a student roster identity."""
    session = db.sessions.get_session(session_id)
    if not session:
        raise NotFoundError(f"Session '{session_id}' not found.")

    p_id = db.attendance.map_roster_participant(
        session_id=session_id,
        track_id=payload.track_id,
        roster_name=payload.roster_name,
        student_id=payload.student_id,
        notes=payload.notes,
    )

    db.audit.log_event(
        event_type="roster_mapped",
        entity_type="attendance",
        entity_id=session_id,
        actor_id=current_user.get("id", "guest_instructor"),
        action="map_participant",
        details={"track_id": payload.track_id, "roster_name": payload.roster_name},
    )

    return APIResponse(
        status="success",
        data={"participant_id": p_id, "session_id": session_id, "track_id": payload.track_id, "roster_name": payload.roster_name},
        correlation_id=getattr(request.state, "correlation_id", None),
    )

