"""Recommendation and instructor feedback schemas."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class RecommendationOut(BaseModel):
    """Pedagogical recommendation model."""

    id: str
    session_id: str
    timestamp: float
    condition: str
    explanation: str
    suggestion: str
    confidence: str
    rule_source: str
    priority: str = "Medium"
    supporting_metrics: Dict[str, Any] = Field(default_factory=dict)


class FeedbackIn(BaseModel):
    """Payload to record instructor feedback on a recommendation."""

    action: str = Field(
        description="Action taken on the recommendation",
        pattern="^(accept|dismiss|mark_useful|mark_irrelevant)$",
        examples=["accept"],
    )
    rating: Optional[int] = Field(default=None, ge=1, le=5, description="Optional 1-5 satisfaction rating")
    comment: Optional[str] = Field(default=None, max_length=1000, description="Optional qualitative feedback")
    rule_name: Optional[str] = Field(default=None, description="Rule triggering this recommendation")


class FeedbackOut(BaseModel):
    """Logged feedback record."""

    id: str
    recommendation_id: Optional[str] = None
    session_id: str
    user_id: Optional[str] = None
    action: str
    rating: Optional[int] = None
    comment: Optional[str] = None
    rule_name: Optional[str] = None
    created_at: str


class FeedbackStatsOut(BaseModel):
    """Aggregated feedback statistics."""

    total_feedback_events: int
    accepted_count: int
    dismissed_count: int
    useful_count: int
    irrelevant_count: int
    acceptance_rate: float
    dismissal_rate: float
    average_rating: Optional[float] = None

