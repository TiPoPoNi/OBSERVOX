"""Session and longitudinal analytics schemas."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class TechnicalQualityOut(BaseModel):
    """Acoustic and visual sensor quality metrics."""

    mean_snr_db: float = Field(description="Estimated signal-to-noise ratio in decibels")
    clipping_events_count: int = Field(description="Count of digital audio clipping occurrences")
    high_noise_windows_percentage: float = Field(description="Percentage of windows with high background noise")


class SessionAnalyticsOut(BaseModel):
    """Comprehensive analytical summary of a classroom session."""

    session_id: str
    title: str
    duration_seconds: float
    visual_observation_coverage_percentage: float = Field(description="Percentage of windows with confident visual presence")
    audio_activity_ratio: float = Field(description="Acoustic vocal activity ratio")
    modality_agreement_score: float = Field(description="Alignment score between visual and acoustic signals (0.0 to 1.0)")
    mean_activity_score: float = Field(description="Average combined multimodal activity score (0 to 100)")
    mean_confidence: float = Field(description="Average sensor confidence")
    total_recommendations: int
    technical_quality: TechnicalQualityOut


class MetricComparisonOut(BaseModel):
    """Metric comparison between baseline and target session."""

    baseline: float
    target: float
    delta: float


class LongitudinalComparisonOut(BaseModel):
    """Comparison between two classroom sessions with pedagogical compatibility guardrail."""

    session_a_id: str
    session_b_id: str
    session_a_type: str
    session_b_type: str
    is_compatible: bool = Field(description="False if session pedagogical types diverge fundamentally")
    compatibility_warning: Optional[str] = Field(default=None, description="Explains why direct numerical comparison may be misleading")
    metrics: Dict[str, MetricComparisonOut]

