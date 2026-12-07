"""Pedagogical recommendation agent and teaching suggestions."""

from attendance_agent.agent.recommendations import (
    PRIORITY_RANK,
    BaseRecommendationRule,
    HighInteractionPeriodRule,
    IncreasingNoiseRule,
    MissingModalityRule,
    ProlongedSilenceRule,
    ReducedVisualPresenceRule,
    SustainedLowActivityRule,
    TeachingRecommendationEngine,
)

__all__ = [
    "PRIORITY_RANK",
    "BaseRecommendationRule",
    "HighInteractionPeriodRule",
    "IncreasingNoiseRule",
    "MissingModalityRule",
    "ProlongedSilenceRule",
    "ReducedVisualPresenceRule",
    "SustainedLowActivityRule",
    "TeachingRecommendationEngine",
]
