"""Adaptive Classroom Intelligence Agent package."""

from observox.agent.context_manager import (
    SUPPORTED_SESSION_TYPES,
    RecommendationContextManager,
)
from observox.agent.evaluation import (
    AgentEvaluationReport,
    RecommendationAgentEvaluator,
)
from observox.agent.feedback import (
    AdaptiveFeedbackManager,
    RecommendationFeedback,
)
from observox.agent.llm_explainer import LLMRecommendationExplainer
from observox.agent.recommendation_engine import (
    RuleBasedRecommendationEngine,
    TeachingRecommendationEngine,
)
from observox.agent.rules import (
    BaseRecommendationRule,
    HighInteractionPeriodRule,
    IncreasingNoiseRule,
    MissingModalityRule,
    PoorCameraVisibilityRule,
    ProlongedSilenceRule,
    ReducedVisualPresenceRule,
    SuddenActivityShiftRule,
    SustainedLowActivityRule,
)
from observox.core.schemas.recommendation import (
    PRIORITY_RANK,
    Recommendation,
    RecommendationPriority,
)

__all__ = [
    "TeachingRecommendationEngine",
    "RecommendationContextManager",
    "AdaptiveFeedbackManager",
    "RecommendationFeedback",
    "AgentEvaluationReport",
    "RecommendationAgentEvaluator",
    "LLMRecommendationExplainer",
    "BaseRecommendationRule",
    "SustainedLowActivityRule",
    "IncreasingNoiseRule",
    "ReducedVisualPresenceRule",
    "HighInteractionPeriodRule",
    "MissingModalityRule",
    "ProlongedSilenceRule",
    "PoorCameraVisibilityRule",
    "SuddenActivityShiftRule",
    "Recommendation",
    "RecommendationPriority",
    "PRIORITY_RANK",
    "SUPPORTED_SESSION_TYPES",
]
