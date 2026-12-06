"""Analytics and longitudinal trend endpoints."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, Request

from observox.analytics.longitudinal import (
    compare_sessions,
    compute_monthly_summary,
    compute_weekly_summary,
    track_recording_quality_trends,
)
from observox.analytics.session_analytics import generate_session_summary
from observox.api.dependencies import get_current_user, get_db
from observox.api.schemas.analytics import LongitudinalComparisonOut, MetricComparisonOut, SessionAnalyticsOut, TechnicalQualityOut
from observox.api.schemas.common import APIResponse
from observox.core.exceptions.base import NotFoundError
from observox.database.repository import DatabaseManager

router = APIRouter(prefix="/api/v1", tags=["Analytics & Trends"])


@router.get("/sessions/{session_id}/analytics", response_model=APIResponse[SessionAnalyticsOut])
def get_session_analytics(
    session_id: str,
    request: Request,
    db: DatabaseManager = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> APIResponse[SessionAnalyticsOut]:
    """Compile comprehensive session analytics including observation coverage and SNR."""
    session = db.sessions.get_session(session_id)
    if not session:
        raise NotFoundError(f"Session '{session_id}' not found.")

    raw_summary = generate_session_summary(db, session_id)
    tq = raw_summary.get("technical_quality", {})
    tq_out = TechnicalQualityOut(
        mean_snr_db=float(tq.get("mean_snr_db", 0.0)),
        clipping_events_count=int(tq.get("clipping_events_count", 0)),
        high_noise_windows_percentage=float(tq.get("high_noise_windows_percentage", 0.0)),
    )

    data = SessionAnalyticsOut(
        session_id=session_id,
        title=raw_summary.get("title", session.get("title", "")),
        duration_seconds=float(raw_summary.get("duration_seconds", 0.0)),
        visual_observation_coverage_percentage=float(raw_summary.get("visual_observation_coverage_percentage", 0.0)),
        audio_activity_ratio=float(raw_summary.get("audio_activity_ratio", 0.0)),
        modality_agreement_score=float(raw_summary.get("modality_agreement_score", 0.0)),
        mean_activity_score=float(raw_summary.get("activity", {}).get("mean_activity_score", 0.0)),
        mean_confidence=float(raw_summary.get("mean_confidence", 0.0)),
        total_recommendations=int(raw_summary.get("recommendations", {}).get("total", 0)),
        technical_quality=tq_out,
    )

    return APIResponse(
        status="success",
        data=data,
        correlation_id=getattr(request.state, "correlation_id", None),
    )


@router.get("/analytics/compare", response_model=APIResponse[LongitudinalComparisonOut])
def compare_two_sessions(
    session_a_id: str = Query(description="Baseline session ID"),
    session_b_id: str = Query(description="Target session ID to compare against baseline"),
    request: Request = None,
    db: DatabaseManager = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> APIResponse[LongitudinalComparisonOut]:
    """Compare two sessions across metrics with explicit pedagogical compatibility checks."""
    sess_a = db.sessions.get_session(session_a_id)
    if not sess_a:
        raise NotFoundError(f"Baseline session '{session_a_id}' not found.")
    sess_b = db.sessions.get_session(session_b_id)
    if not sess_b:
        raise NotFoundError(f"Target session '{session_b_id}' not found.")

    sum_a = generate_session_summary(db, session_a_id)
    sum_b = generate_session_summary(db, session_b_id)

    raw_comp = compare_sessions(sum_a, sum_b)
    metrics_out = {
        k: MetricComparisonOut(**v) for k, v in raw_comp.get("metrics", {}).items()
    }

    data = LongitudinalComparisonOut(
        session_a_id=raw_comp["session_a_id"],
        session_b_id=raw_comp["session_b_id"],
        session_a_type=raw_comp["session_a_type"],
        session_b_type=raw_comp["session_b_type"],
        is_compatible=raw_comp["is_compatible"],
        compatibility_warning=raw_comp["compatibility_warning"],
        metrics=metrics_out,
    )

    return APIResponse(
        status="success",
        data=data,
        correlation_id=getattr(request.state, "correlation_id", None) if request else None,
    )


@router.get("/analytics/longitudinal", response_model=APIResponse[Dict[str, Any]])
def get_longitudinal_aggregates(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    db: DatabaseManager = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> APIResponse[Dict[str, Any]]:
    """Retrieve weekly and monthly longitudinal trend aggregations across past sessions."""
    sessions = db.sessions.list_sessions(limit=limit)
    summaries = [generate_session_summary(db, s["id"]) for s in sessions]

    weekly = compute_weekly_summary(summaries)
    monthly = compute_monthly_summary(summaries)
    quality = track_recording_quality_trends(summaries)

    return APIResponse(
        status="success",
        data={
            "total_sessions_analyzed": len(summaries),
            "weekly_summaries": weekly,
            "monthly_summaries": monthly,
            "quality_trends": quality,
        },
        correlation_id=getattr(request.state, "correlation_id", None),
    )

