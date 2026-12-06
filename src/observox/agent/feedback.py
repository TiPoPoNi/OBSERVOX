"""Instructor feedback collection and preference adaptation manager.

Enables educators to accept, dismiss, rate, and comment on recommendations.
Adapts notification sensitivity and cooldowns safely without retraining underlying models.
"""

from __future__ import annotations

import datetime
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Set

from observox.config.logging_config import get_logger

logger = get_logger("observox.agent.feedback")


@dataclass
class RecommendationFeedback:
    """Feedback provided by an instructor regarding a generated recommendation."""

    recommendation_id: str
    session_id: str
    action: str  # "accept", "dismiss", "mark_useful", "mark_irrelevant"
    instructor_rating: Optional[int] = None  # 1 (not helpful) to 5 (very helpful)
    comments: Optional[str] = None
    rule_source: Optional[str] = None
    timestamp: float = field(default_factory=lambda: datetime.datetime.now(datetime.timezone.utc).timestamp())
    action_taken: bool = False

    def __post_init__(self) -> None:
        if self.action == "accept":
            self.action_taken = True
        if self.instructor_rating is None:
            if self.action in ("accept", "mark_useful"):
                self.instructor_rating = 5
            elif self.action in ("dismiss", "mark_irrelevant"):
                self.instructor_rating = 1

    def to_dict(self) -> Dict[str, Any]:
        """Convert feedback record to dictionary."""
        return asdict(self)


class AdaptiveFeedbackManager:
    """Manages instructor feedback history and computes non-destructive sensitivity adjustments."""

    def __init__(self, suppression_threshold: int = 3) -> None:
        self.suppression_threshold = suppression_threshold
        self._feedback_records: List[RecommendationFeedback] = []

        # Instructor-specific preference ledger (by rule_source)
        self.dismissal_counts: Dict[str, int] = {}
        self.acceptance_counts: Dict[str, int] = {}
        self.usefulness_ratings: Dict[str, List[int]] = {}
        self.suppressed_rules: Set[str] = set()
        self.adapted_cooldown_multipliers: Dict[str, float] = {}
        self.adapted_threshold_multipliers: Dict[str, float] = {}

    def record_feedback(self, feedback: RecommendationFeedback) -> None:
        """Record a feedback event and update preference adaptations.

        Args:
            feedback: RecommendationFeedback instance.
        """
        self._feedback_records.append(feedback)
        rule_id = feedback.rule_source or "unknown_rule"

        if feedback.action in ("accept", "mark_useful"):
            self.acceptance_counts[rule_id] = self.acceptance_counts.get(rule_id, 0) + 1
            if feedback.instructor_rating:
                self.usefulness_ratings.setdefault(rule_id, []).append(feedback.instructor_rating)
            # Reset suppression if instructor marks rule useful again
            if rule_id in self.suppressed_rules:
                self.suppressed_rules.remove(rule_id)
            # Revert cooldown multiplier towards baseline 1.0
            cur_cd = self.adapted_cooldown_multipliers.get(rule_id, 1.0)
            self.adapted_cooldown_multipliers[rule_id] = max(1.0, cur_cd * 0.8)

        elif feedback.action in ("dismiss", "mark_irrelevant"):
            self.dismissal_counts[rule_id] = self.dismissal_counts.get(rule_id, 0) + 1
            if feedback.instructor_rating:
                self.usefulness_ratings.setdefault(rule_id, []).append(feedback.instructor_rating)

            # Adapt sensitivity: increase cooldown to prevent fatigue
            cur_cd = self.adapted_cooldown_multipliers.get(rule_id, 1.0)
            self.adapted_cooldown_multipliers[rule_id] = min(3.0, cur_cd * 1.5)

            # If dismissed repeatedly, suppress for current session
            if self.dismissal_counts[rule_id] >= self.suppression_threshold:
                self.suppressed_rules.add(rule_id)
                logger.info(
                    "Rule '%s' suppressed after %d dismissals/irrelevant ratings",
                    rule_id, self.dismissal_counts[rule_id]
                )

    def is_rule_suppressed(self, rule_id: str) -> bool:
        """Check if a rule is currently suppressed by instructor preference."""
        return rule_id in self.suppressed_rules

    def get_cooldown_multiplier(self, rule_id: str) -> float:
        """Get adapted cooldown multiplier for a rule (default 1.0)."""
        return self.adapted_cooldown_multipliers.get(rule_id, 1.0)

    def get_threshold_multiplier(self, rule_id: str) -> float:
        """Get adapted sensitivity threshold multiplier for a rule (default 1.0)."""
        return self.adapted_threshold_multipliers.get(rule_id, 1.0)

    def get_all_feedback(self) -> List[RecommendationFeedback]:
        """Retrieve all recorded feedback instances."""
        return list(self._feedback_records)

    def get_statistics(self) -> Dict[str, Any]:
        """Compute aggregate feedback statistics."""
        total = len(self._feedback_records)
        if total == 0:
            return {
                "total_feedback": 0,
                "acceptance_rate": 0.0,
                "dismissal_rate": 0.0,
                "mean_rating": 0.0,
                "suppressed_rules_count": 0,
            }

        accepts = sum(1 for f in self._feedback_records if f.action in ("accept", "mark_useful"))
        dismissals = sum(1 for f in self._feedback_records if f.action in ("dismiss", "mark_irrelevant"))
        ratings = [f.instructor_rating for f in self._feedback_records if f.instructor_rating is not None]
        mean_r = float(sum(ratings) / len(ratings)) if ratings else 0.0

        return {
            "total_feedback": total,
            "acceptance_rate": round(accepts / total, 3),
            "dismissal_rate": round(dismissals / total, 3),
            "mean_rating": round(mean_r, 2),
            "suppressed_rules_count": len(self.suppressed_rules),
            "suppressed_rules": list(self.suppressed_rules),
        }
