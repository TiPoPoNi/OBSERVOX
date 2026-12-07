"""Contextual pedagogical recommendation rules and decision-support engine.

Backward-compatibility shim re-exporting from observox.agent.
"""

from __future__ import annotations

from observox.agent.rules import (
    BaseRecommendationRule,
    HighInteractionPeriodRule,
    IncreasingNoiseRule,
    MissingModalityRule,
    ProlongedSilenceRule,
    ReducedVisualPresenceRule,
    SustainedLowActivityRule,
)
from observox.agent.recommendation_engine import (
    PRIORITY_RANK,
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
