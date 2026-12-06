"""Evaluation framework for the adaptive recommendation agent.

Quantifies recommendation quality, acceptance rates, dismissal frequencies,
repetition rates, and alert fatigue without ungrounded pedagogical claims.
"""

from __future__ import annotations

import collections
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional
import numpy as np

from observox.agent.feedback import RecommendationFeedback
from observox.core.schemas.recommendation import Recommendation


@dataclass
class AgentEvaluationReport:
    """Quantitative performance and acceptance metrics for the recommendation agent."""

    total_recommendations: int
    total_feedback_events: int
    acceptance_rate: float
    dismissal_rate: float
    usefulness_rate: float
    repetition_rate_per_10min: float
    false_alert_rate: float
    per_rule_distribution: Dict[str, int]
    per_priority_distribution: Dict[str, int]
    epistemic_notice: str = (
        "Metrics evaluate system recommendation frequency and instructor feedback only. "
        "Does NOT claim improved student learning outcomes without a formal empirical classroom study."
    )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class RecommendationAgentEvaluator:
    """Evaluates agent utility and alert fatigue from recommendation logs and feedback."""

    @staticmethod
    def evaluate(
        recommendations: List[Recommendation],
        feedback_list: List[RecommendationFeedback],
        session_duration_minutes: float = 60.0,
    ) -> AgentEvaluationReport:
        """Calculate complete agent evaluation metrics across a session or collection of sessions.

        Args:
            recommendations: Generated Recommendation objects.
            feedback_list: Associated RecommendationFeedback records.
            session_duration_minutes: Total observed duration in minutes.

        Returns:
            AgentEvaluationReport: Structured report with rates and distributions.
        """
        n_recs = len(recommendations)
        n_fb = len(feedback_list)

        # Map feedback by recommendation_id
        fb_by_rec: Dict[str, RecommendationFeedback] = {
            fb.recommendation_id: fb for fb in feedback_list
        }

        # Rule and priority distributions
        rule_counts = collections.Counter(r.rule_source for r in recommendations)
        prio_counts = collections.Counter(r.priority for r in recommendations)

        # Acceptance, Dismissal, and Usefulness
        accept_count = sum(1 for fb in feedback_list if fb.action in ("accept", "mark_useful"))
        dismiss_count = sum(1 for fb in feedback_list if fb.action in ("dismiss", "mark_irrelevant"))

        # Useful rating: rating >= 4
        useful_count = sum(1 for fb in feedback_list if fb.instructor_rating and fb.instructor_rating >= 4)
        rated_count = sum(1 for fb in feedback_list if fb.instructor_rating is not None)

        acc_rate = round(accept_count / n_fb, 3) if n_fb > 0 else 0.0
        dism_rate = round(dismiss_count / n_fb, 3) if n_fb > 0 else 0.0
        useful_rate = round(useful_count / rated_count, 3) if rated_count > 0 else 0.0

        # Repetition rate: recommendations of the same rule within 10 minutes
        ten_min_intervals = max(1.0, session_duration_minutes / 10.0)
        repetition_rate = round(n_recs / ten_min_intervals, 2)

        # False alert rate: percentage of recommendations dismissed or marked irrelevant
        false_alert_rate = round(dismiss_count / n_recs, 3) if n_recs > 0 else 0.0

        return AgentEvaluationReport(
            total_recommendations=n_recs,
            total_feedback_events=n_fb,
            acceptance_rate=acc_rate,
            dismissal_rate=dism_rate,
            usefulness_rate=useful_rate,
            repetition_rate_per_10min=repetition_rate,
            false_alert_rate=false_alert_rate,
            per_rule_distribution=dict(rule_counts),
            per_priority_distribution=dict(prio_counts),
        )

