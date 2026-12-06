"""Export and reporting endpoints for HTML, JSON, and CSV observation reports."""

from __future__ import annotations

from typing import Any, Dict
from fastapi import APIRouter, Depends, Response
from fastapi.responses import HTMLResponse

from observox.api.dependencies import get_current_user, get_db, get_export_service
from observox.core.exceptions.base import NotFoundError
from observox.database.repository import DatabaseManager
from observox.services.export_service import ExportService

router = APIRouter(prefix="/api/v1/sessions/{session_id}/reports", tags=["Reports & Exports"])


@router.get("/html", response_class=HTMLResponse)
def get_html_report(
    session_id: str,
    db: DatabaseManager = Depends(get_db),
    export_service: ExportService = Depends(get_export_service),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> HTMLResponse:
    """Download or view publication-grade printable HTML observation report."""
    session = db.sessions.get_session(session_id)
    if not session:
        raise NotFoundError(f"Session '{session_id}' not found.")

    html_content = export_service.generate_html_report(session_id)
    return HTMLResponse(content=html_content, status_code=200)


@router.get("/json")
def get_json_report(
    session_id: str,
    db: DatabaseManager = Depends(get_db),
    export_service: ExportService = Depends(get_export_service),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Response:
    """Download full structured JSON session observation export."""
    session = db.sessions.get_session(session_id)
    if not session:
        raise NotFoundError(f"Session '{session_id}' not found.")

    json_str = export_service.generate_session_json(session_id)
    return Response(
        content=json_str,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="observox_session_{session_id}.json"'},
    )


@router.get("/csv")
def get_csv_report(
    session_id: str,
    db: DatabaseManager = Depends(get_db),
    export_service: ExportService = Depends(get_export_service),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Response:
    """Download multi-section CSV report containing attendance and timeline."""
    session = db.sessions.get_session(session_id)
    if not session:
        raise NotFoundError(f"Session '{session_id}' not found.")

    csv_text = export_service.generate_full_session_csv(session_id)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="observox_session_{session_id}.csv"'},
    )

