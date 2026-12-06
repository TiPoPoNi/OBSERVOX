"""Context management, session profiles, and anti-fatigue cooldown ledger."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Set

from observox.agent.feedback import AdaptiveFeedbackManager, RecommendationFeedback
from observox.config.logging_config import get_logger
from observox.core.schemas.fusion import WindowActivityScore
from observox.core.schemas.recommendation import Recommendation

logger = get_logger("observox.agent.context")

SUPPORTED_SESSION_TYPES = [
    "lecture",
    "interactive_seminar",
    "lab_workshop",
    "quiet_study_or_exam",
]


class RecommendationContextManager:
    """Maintains session profile, temporal activity history, and anti-fatigue cooldowns."""

    def __init__(
        self,
        cooldown_seconds: float = 30.0,
        session_id: str = "default_session",
        session_type: str = "lecture",
        instructor_id: str = "default_instructor",
        feedback_manager: Optional[AdaptiveFeedbackManager] = None,
    ) -> None:
        self.cooldown_seconds = max(5.0, float(cooldown_seconds))
        self.session_id = session_id
        self.session_type = session_type.lower().strip()
        self.instructor_id = instructor_id
        self.feedback_manager = feedback_manager or AdaptiveFeedbackManager()

        self._last_triggered: Dict[str, float] = {}
        self._history: List[Recommendation] = []
        self._window_history: List[WindowActivityScore] = []
        self.trigger_counts: Dict[str, int] = {}

    def is_on_cooldown(self, rule_id: str, current_time: float) -> bool:
        """Check whether a rule is within its adapted anti-fatigue cooldown period."""
        last_time = self._last_triggered.get(rule_id, -999999.0)
        multiplier = self.feedback_manager.get_cooldown_multiplier(rule_id)
        effective_cooldown = self.cooldown_seconds * multiplier
        return (current_time - last_time) < effective_cooldown

    def is_rule_suppressed(self, rule_id: str) -> bool:
        """Check if a rule is contextually irrelevant or instructor-suppressed.

        For example:
        - During 'quiet_study_or_exam', rules warning about low acoustic participation or silence
          are contextually suppressed because silence is expected.
        - Rules repeatedly dismissed by the instructor are suppressed.
        """
        # 1. Instructor feedback suppression
        if self.feedback_manager.is_rule_suppressed(rule_id):
            return True

        # 2. Contextual session-type suppression
        if self.session_type == "quiet_study_or_exam":
            if rule_id in ("prolonged_silence", "sustained_low_activity", "reduced_speech_activity"):
                return True

        return False

    def record_trigger(self, rule_id: str, timestamp: float, recommendation: Recommendation) -> None:
        """Record rule trigger, increment trigger counts, and append to history."""
        self._last_triggered[rule_id] = timestamp
        self.trigger_counts[rule_id] = self.trigger_counts.get(rule_id, 0) + 1
        self._history.append(recommendation)

    def append_window(self, window: WindowActivityScore) -> None:
        """Record window score in sliding history."""
        self._window_history.append(window)

    def get_window_history(self) -> List[WindowActivityScore]:
        """Retrieve recorded window timeline history."""
        return list(self._window_history)

    def get_history(self) -> List[Recommendation]:
        """Retrieve all recommendations generated."""
        return list(self._history)

    def clear(self) -> None:
        """Reset internal history, trigger counts, and cooldown state."""
        self._history.clear()
        self._window_history.clear()
        self._last_triggered.clear()
        self.trigger_counts.clear()

    def get_context_snapshot(self) -> Dict[str, Any]:
        """Return a structured, privacy-preserving snapshot of current context."""
        return {
            "session_id": self.session_id,
            "session_type": self.session_type,
            "instructor_id": self.instructor_id,
            "recorded_windows_count": len(self._window_history),
            "recommendations_count": len(self._history),
            "trigger_counts": dict(self.trigger_counts),
            "feedback_statistics": self.feedback_manager.get_statistics(),
        }
