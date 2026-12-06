"""Context-aware adaptive pedagogical recommendation engine.

Analyzes multimodal activity timelines and generates contextual, transparent,
non-judgmental teaching suggestions for classroom instructors. Adapts to session
types, historical instructor feedback, and anti-fatigue cooldowns. Operates completely
offline without external LLM dependencies, with optional natural language explanation support.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from observox.agent.context_manager import RecommendationContextManager
from observox.agent.evaluation import AgentEvaluationReport, RecommendationAgentEvaluator
from observox.agent.feedback import AdaptiveFeedbackManager, RecommendationFeedback
from observox.agent.llm_explainer import LLMRecommendationExplainer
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
from observox.config.logging_config import get_logger
from observox.config.settings import AgentConfig, get_config
from observox.core.schemas.fusion import WindowActivityScore
from observox.core.schemas.recommendation import PRIORITY_RANK, Recommendation

logger = get_logger("observox.agent.engine")


class TeachingRecommendationEngine:
    """Orchestrates evidence-grounded rule evaluation, deduplication, cooldowns, and feedback."""

    def __init__(
        self,
        config: Optional[AgentConfig] = None,
        rules: Optional[List[BaseRecommendationRule]] = None,
        context: Optional[RecommendationContextManager] = None,
        session_type: str = "lecture",
        explainer: Optional[LLMRecommendationExplainer] = None,
    ) -> None:
        """Initialize recommendation engine with configuration, rules, and context.

        Args:
            config: Optional AgentConfig instance. If None, loaded from application config.
            rules: Optional custom rule collection.
            context: Optional RecommendationContextManager instance.
            session_type: Classroom setting ('lecture', 'interactive_seminar', 'lab_workshop', 'quiet_study_or_exam').
            explainer: Optional LLMRecommendationExplainer instance.
        """
        self.config = config or get_config().agent
        self.feedback_manager = AdaptiveFeedbackManager()
        self.context = context or RecommendationContextManager(
            cooldown_seconds=self.config.cooldown_seconds,
            session_type=session_type,
            feedback_manager=self.feedback_manager,
        )
        self.explainer = explainer or LLMRecommendationExplainer(enabled=False)

        # Default rule set covering pedagogical and sensor-quality indicators
        self.rules: List[BaseRecommendationRule] = rules or [
            SustainedLowActivityRule(
                threshold=self.config.sustained_low_threshold,
                min_windows=self.config.sustained_low_windows,
            ),
            IncreasingNoiseRule(
                high_noise_threshold=self.config.high_noise_threshold,
            ),
            ReducedVisualPresenceRule(
                threshold=self.config.reduced_visual_threshold,
            ),
            HighInteractionPeriodRule(
                min_audio=self.config.high_interaction_audio,
                min_movement=self.config.high_interaction_movement,
            ),
            MissingModalityRule(max_confidence=0.6),
            ProlongedSilenceRule(
                min_windows=self.config.prolonged_silence_windows,
                max_audio=5.0,
                min_visual=self.config.reduced_visual_threshold,
            ),
            PoorCameraVisibilityRule(min_confidence=0.50),
            SuddenActivityShiftRule(delta_threshold=40.0),
        ]

    def set_session_type(self, session_type: str) -> None:
        """Update classroom session profile type."""
        self.context.session_type = session_type.lower().strip()
        logger.info("Updated engine session type to '%s'", self.context.session_type)

    def add_rule(self, rule: BaseRecommendationRule) -> None:
        """Register a new recommendation rule into the engine."""
        self.rules.append(rule)
        logger.info("Registered rule '%s' (%s)", rule.name, rule.rule_id)

    def record_instructor_feedback(
        self,
        recommendation_id: str,
        session_id: str,
        action: str,
        rating: Optional[int] = None,
        comments: Optional[str] = None,
        rule_source: Optional[str] = None,
    ) -> None:
        """Record instructor feedback on a generated recommendation."""
        fb = RecommendationFeedback(
            recommendation_id=recommendation_id,
            session_id=session_id,
            action=action,
            instructor_rating=rating,
            comments=comments,
            rule_source=rule_source,
        )
        self.feedback_manager.record_feedback(fb)
        # Also update in-memory recommendation status if present
        for rec in self.context.get_history():
            if rec.id == recommendation_id:
                rec.feedback_status = action
                break

    def evaluate_window(
        self,
        session_id: str,
        current_window: WindowActivityScore,
        history: List[WindowActivityScore],
    ) -> List[Recommendation]:
        """Evaluate all active rules on the current window with cooldown and context checks.

        Args:
            session_id: Unique session identifier.
            current_window: Latest window activity score.
            history: Chronological list of previous window scores in session.

        Returns:
            List[Recommendation]: Triggered recommendations sorted by priority.
        """
        triggered: List[Recommendation] = []
        self.context.append_window(current_window)

        for rule in self.rules:
            # Check contextual or instructor suppression
            if self.context.is_rule_suppressed(rule.rule_id):
                continue

            # Check adapted anti-fatigue cooldown
            if self.context.is_on_cooldown(rule.rule_id, current_window.window_end):
                continue

            rec = rule.evaluate(session_id, current_window, history, context=self.context)
            if rec is not None:
                # Optionally augment with natural language explanation
                if self.explainer and self.explainer.enabled:
                    nl_exp = self.explainer.generate_explanation(rec, session_type=self.context.session_type)
                    rec.explanation = nl_exp
                    rec.reasoning = nl_exp

                self.context.record_trigger(rule.rule_id, current_window.window_end, rec)
                triggered.append(rec)
                logger.debug(
                    "Rule '%s' triggered at %.1fs (Priority: %s)",
                    rule.rule_id,
                    current_window.window_end,
                    rec.priority,
                )

        # Sort recommendations by priority: Urgent (1) -> Warning (2) -> Medium (3) -> Info (4)
        triggered.sort(key=lambda r: PRIORITY_RANK.get(r.priority, 99))
        return triggered

    def evaluate_timeline(
        self,
        session_id: str,
        timeline: List[WindowActivityScore],
    ) -> List[Recommendation]:
        """Evaluate rules sequentially across an entire session activity timeline.

        Args:
            session_id: Session identifier.
            timeline: Full chronological sequence of window activity scores.

        Returns:
            List[Recommendation]: All recommendations produced throughout the timeline.
        """
        all_recs: List[Recommendation] = []
        history: List[WindowActivityScore] = []

        for score in timeline:
            recs = self.evaluate_window(session_id, score, history)
            all_recs.extend(recs)
            history.append(score)

        return all_recs

    def evaluate_performance(self, session_duration_minutes: float = 60.0) -> AgentEvaluationReport:
        """Generate comprehensive performance and acceptance evaluation report."""
        return RecommendationAgentEvaluator.evaluate(
            recommendations=self.context.get_history(),
            feedback_list=self.feedback_manager.get_all_feedback(),
            session_duration_minutes=session_duration_minutes,
        )

    def get_history(self) -> List[Recommendation]:
        """Return all historical recommendations generated by this engine instance."""
        return self.context.get_history()

    def clear_history(self) -> None:
        """Reset internal recommendation history, cooldown timers, and trigger counts."""
        self.context.clear()


# Backward compatibility and alternative naming aliases
RuleBasedRecommendationEngine = TeachingRecommendationEngine
