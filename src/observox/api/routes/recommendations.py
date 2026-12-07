"""Pedagogical recommendation and instructor feedback endpoints."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, Request

from observox.api.dependencies import get_current_user, get_db, require_roles
from observox.api.schemas.common import APIResponse
from observox.api.schemas.recommendation import FeedbackIn, FeedbackOut, FeedbackStatsOut, RecommendationOut
from observox.core.exceptions.base import NotFoundError
from observox.database.repository import DatabaseManager

router = APIRouter(prefix="/api/v1", tags=["Recommendations & Feedback"])


@router.get("/sessions/{session_id}/recommendations", response_model=APIResponse[List[RecommendationOut]])
def list_session_recommendations(
    session_id: str,
    request: Request,
    priority: Optional[str] = Query(default=None),
    db: DatabaseManager = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> APIResponse[List[RecommendationOut]]:
    """Retrieve pedagogical recommendations logged for a session."""
    session = db.sessions.get_session(session_id)
    if not session:
        raise NotFoundError(f"Session '{session_id}' not found.")

    recs_raw = db.recommendations.get_recommendations(session_id, priority=priority)
    items = [RecommendationOut(**r) for r in recs_raw]

    return APIResponse(
        status="success",
        data=items,
        correlation_id=getattr(request.state, "correlation_id", None),
    )


@router.post("/recommendations/{recommendation_id}/feedback", response_model=APIResponse[FeedbackOut], status_code=201)
def record_instructor_feedback(
    recommendation_id: str,
    payload: FeedbackIn,
    request: Request,
    session_id: str = Query(description="Target session ID"),
    db: DatabaseManager = Depends(get_db),
    current_user: Dict[str, Any] = Depends(require_roles(["admin", "instructor"])),
) -> APIResponse[FeedbackOut]:
    """Record instructor action (accept, dismiss, mark_useful, mark_irrelevant) on a recommendation."""
    user_id = current_user.get("id", "guest_instructor")
    entry = db.feedback.record_feedback(
        session_id=session_id,
        recommendation_id=recommendation_id,
        action=payload.action,
        user_id=user_id,
        rating=payload.rating,
        comment=payload.comment,
        rule_name=payload.rule_name,
    )

    db.audit.log_event(
        event_type="recommendation_feedback",
        entity_type="recommendation",
        entity_id=recommendation_id,
        actor_id=user_id,
        action=payload.action,
        details={"session_id": session_id, "rating": payload.rating},
    )

    return APIResponse(
        status="success",
        data=FeedbackOut(**entry),
        correlation_id=getattr(request.state, "correlation_id", None),
    )


@router.get("/feedback/stats", response_model=APIResponse[FeedbackStatsOut])
def get_feedback_statistics(
    request: Request,
    db: DatabaseManager = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> APIResponse[FeedbackStatsOut]:
    """Retrieve aggregated instructor feedback metrics across all recorded recommendations."""
    stats = db.feedback.get_feedback_stats()
    return APIResponse(
        status="success",
        data=FeedbackStatsOut(**stats),
        correlation_id=getattr(request.state, "correlation_id", None),
    )

