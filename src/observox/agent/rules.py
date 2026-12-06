"""Deterministic pedagogical recommendation rules with evidence grounding.

Evaluates multimodal activity scores and historical context to generate contextual,
actionable, and transparent teaching suggestions. Rules are strictly evidence-based
and avoid unfounded assumptions regarding student cognitive or emotional states.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from observox.core.schemas.fusion import WindowActivityScore
from observox.core.schemas.recommendation import Recommendation


def _to_percentage(value: float) -> float:
    """Normalize input value to 0-100 scale regardless of ratio or percentage."""
    if 0.0 <= value <= 1.0 and value > 0.0:
        return value * 100.0
    return value


class BaseRecommendationRule(ABC):
    """Abstract base class for pedagogical decision support rules."""

    rule_id: str = "base_rule"
    name: str = "Base Rule"
    description: str = "Base rule description"

    @abstractmethod
    def evaluate(
        self,
        session_id: str,
        current_window: WindowActivityScore,
        history: List[WindowActivityScore],
        context: Optional[Any] = None,
    ) -> Optional[Recommendation]:
        """Evaluate rule conditions against the current window, history, and context."""
        pass


class SustainedLowActivityRule(BaseRecommendationRule):
    """Detects prolonged periods of low multimodal activity proxy."""

    rule_id = "sustained_low_activity"
    name = "Sustained Low Classroom Activity"
    description = "Detects prolonged periods of low multimodal activity proxy."

    def __init__(self, threshold: float = 30.0, min_windows: int = 3) -> None:
        self.threshold = threshold
        self.min_windows = min_windows

    def evaluate(
        self,
        session_id: str,
        current_window: WindowActivityScore,
        history: List[WindowActivityScore],
        context: Optional[Any] = None,
    ) -> Optional[Recommendation]:
        # Contextual suppression: silence is expected during quiet study or exams
        if context and context.is_rule_suppressed(self.rule_id):
            return None

        relevant_windows = history + [current_window]
        if len(relevant_windows) < self.min_windows:
            return None

        recent = relevant_windows[-self.min_windows :]
        if all(w.activity_score < self.threshold for w in recent):
            avg_activity = sum(w.activity_score for w in recent) / len(recent)
            duration = sum(w.window_end - w.window_start for w in recent)

            extended_count = sum(
                1 for w in reversed(relevant_windows) if w.activity_score < self.threshold
            )
            priority = "Urgent" if extended_count >= 5 else "Medium"
            confidence = "High" if all(w.confidence >= 0.7 for w in recent) else "Medium"

            evidence = [
                f"Observed activity score averaged {avg_activity:.1f}/100 over {self.min_windows} intervals ({duration:.1f}s)",
                f"Activity remained below the {self.threshold:.1f} threshold consistently",
                f"Visual presence averaged {sum(w.visual_presence for w in recent)/len(recent):.2f}",
                f"Acoustic activity averaged {sum(w.audio_activity for w in recent)/len(recent):.2f}",
            ]

            return Recommendation(
                id=f"rec-{session_id}-{self.rule_id}-{int(current_window.window_end * 1000)}",
                session_id=session_id,
                timestamp=current_window.window_end,
                condition="Sustained Low Classroom Activity",
                explanation=(
                    f"Observed multimodal activity has remained below {self.threshold:.1f} "
                    f"for {self.min_windows} consecutive intervals ({duration:.1f}s), averaging {avg_activity:.1f}."
                ),
                suggestion=(
                    "Consider introducing a brief formative question, a quick think-pair-share prompt, "
                    "or an interactive comprehension check to re-engage the room."
                ),
                confidence=confidence,
                rule_source=self.rule_id,
                priority=priority,
                supporting_metrics={
                    "consecutive_windows": self.min_windows,
                    "avg_activity": round(avg_activity, 1),
                    "threshold": self.threshold,
                    "duration_seconds": round(duration, 1),
                },
                supporting_evidence=evidence,
                suggested_action="Introduce an interactive formative check or think-pair-share prompt.",
            )
        return None


class IncreasingNoiseRule(BaseRecommendationRule):
    """Detects elevated or spiking ambient acoustic energy."""

    rule_id = "increasing_noise"
    name = "Elevated Classroom Ambient Noise"
    description = "Detects elevated or spiking ambient acoustic energy."

    def __init__(self, high_noise_threshold: float = 0.08) -> None:
        self.high_noise_threshold = high_noise_threshold

    def evaluate(
        self,
        session_id: str,
        current_window: WindowActivityScore,
        history: List[WindowActivityScore],
        context: Optional[Any] = None,
    ) -> Optional[Recommendation]:
        if context and context.is_rule_suppressed(self.rule_id):
            return None

        aud_pct = _to_percentage(current_window.audio_activity)
        if aud_pct >= 80.0:
            evidence = [
                f"Acoustic activity ratio reached {aud_pct:.1f}% in window ending at {current_window.window_end:.1f}s",
                f"Confidence of acoustic measurement: {current_window.confidence:.2f}",
            ]
            return Recommendation(
                id=f"rec-{session_id}-{self.rule_id}-{int(current_window.window_end * 1000)}",
                session_id=session_id,
                timestamp=current_window.window_end,
                condition="Elevated Classroom Ambient Noise",
                explanation=(
                    f"High acoustic activity ({aud_pct:.1f}%) detected in window ending at "
                    f"{current_window.window_end:.1f}s."
                ),
                suggestion=(
                    "If independent or collaborative tasks are active, elevated sound may be productive. "
                    "If whole-class instruction is intended, consider a gentle refocusing cue."
                ),
                confidence="High" if current_window.confidence >= 0.75 else "Medium",
                rule_source=self.rule_id,
                priority="Warning",
                supporting_metrics={
                    "audio_activity": round(aud_pct, 1),
                    "threshold": 80.0,
                },
                supporting_evidence=evidence,
                suggested_action="Use a soft chime or verbal transition cue to bring attention back to the instructor.",
            )
        return None


class ReducedVisualPresenceRule(BaseRecommendationRule):
    """Detects marked drop in visual attendee coverage."""

    rule_id = "reduced_visual_presence"
    name = "Reduced Visual Participant Presence"
    description = "Detects marked drop in visual attendee coverage."

    def __init__(self, threshold: float = 50.0) -> None:
        self.threshold = threshold

    def evaluate(
        self,
        session_id: str,
        current_window: WindowActivityScore,
        history: List[WindowActivityScore],
        context: Optional[Any] = None,
    ) -> Optional[Recommendation]:
        if context and context.is_rule_suppressed(self.rule_id):
            return None

        vis_pct = _to_percentage(current_window.visual_presence)
        if "vision" in current_window.modalities_present and vis_pct < self.threshold:
            evidence = [
                f"Visual presence dropped to {vis_pct:.1f}% (below {self.threshold:.1f}% threshold)",
                f"Participant movement level: {_to_percentage(current_window.movement_level):.1f}%",
            ]
            return Recommendation(
                id=f"rec-{session_id}-{self.rule_id}-{int(current_window.window_end * 1000)}",
                session_id=session_id,
                timestamp=current_window.window_end,
                condition="Reduced Visual Participant Presence",
                explanation=(
                    f"Visual observation coverage dropped to {vis_pct:.1f}% (below threshold {self.threshold:.1f}%)."
                ),
                suggestion=(
                    "Check camera positioning and coverage. If attendees have relocated or grouped away from the capture cone, "
                    "re-align the sensor to preserve observation continuity."
                ),
                confidence="Medium",
                rule_source=self.rule_id,
                priority="Warning",
                supporting_metrics={
                    "visual_presence": round(vis_pct, 1),
                    "threshold": self.threshold,
                },
                supporting_evidence=evidence,
                suggested_action="Verify camera framing and room lighting coverage.",
            )
        return None


class HighInteractionPeriodRule(BaseRecommendationRule):
    """Acknowledges healthy collaborative interaction intervals."""

    rule_id = "high_interaction"
    name = "High Multimodal Interaction Interval"
    description = "Acknowledges healthy collaborative interaction intervals."

    def __init__(self, min_audio: float = 60.0, min_movement: float = 40.0) -> None:
        self.min_audio = min_audio
        self.min_movement = min_movement

    def evaluate(
        self,
        session_id: str,
        current_window: WindowActivityScore,
        history: List[WindowActivityScore],
        context: Optional[Any] = None,
    ) -> Optional[Recommendation]:
        if context and context.is_rule_suppressed(self.rule_id):
            return None

        aud_pct = _to_percentage(current_window.audio_activity)
        mov_pct = _to_percentage(current_window.movement_level)

        if aud_pct >= self.min_audio and mov_pct >= self.min_movement:
            evidence = [
                f"Acoustic participation: {aud_pct:.1f}% (threshold {self.min_audio:.1f}%)",
                f"Physical movement: {mov_pct:.1f}% (threshold {self.min_movement:.1f}%)",
                f"Overall activity score: {current_window.activity_score:.1f}/100",
            ]
            return Recommendation(
                id=f"rec-{session_id}-{self.rule_id}-{int(current_window.window_end * 1000)}",
                session_id=session_id,
                timestamp=current_window.window_end,
                condition="High Multimodal Interaction Interval",
                explanation=(
                    f"Concurrent elevation of acoustic activity ({aud_pct:.1f}%) and "
                    f"physical motion ({mov_pct:.1f}%) observed."
                ),
                suggestion=(
                    "Strong collaborative energy detected. This is a favorable interval for peer discussions "
                    "or hands-on problem solving before transitioning to guided instruction."
                ),
                confidence="High",
                rule_source=self.rule_id,
                priority="Info",
                supporting_metrics={
                    "audio_activity": round(aud_pct, 1),
                    "movement_level": round(mov_pct, 1),
                    "activity_score": round(current_window.activity_score, 1),
                },
                supporting_evidence=evidence,
                suggested_action="Harness collaborative momentum for student-led problem walkthroughs.",
            )
        return None


class MissingModalityRule(BaseRecommendationRule):
    """Warns when sensory input streams are degraded or missing."""

    rule_id = "missing_modality"
    name = "Partial Modality Sensor Observation"
    description = "Warns when sensory input streams are degraded or missing."

    def __init__(self, max_confidence: float = 0.6) -> None:
        self.max_confidence = max_confidence

    def evaluate(
        self,
        session_id: str,
        current_window: WindowActivityScore,
        history: List[WindowActivityScore],
        context: Optional[Any] = None,
    ) -> Optional[Recommendation]:
        if context and context.is_rule_suppressed(self.rule_id):
            return None

        if current_window.confidence <= self.max_confidence:
            missing_parts = []
            if current_window.visual_presence == 0.0:
                missing_parts.append("video")
            if current_window.audio_activity == 0.0:
                missing_parts.append("audio")

            desc = " and ".join(missing_parts) if missing_parts else "unspecified modality"
            evidence = [
                f"Overall signal confidence is {current_window.confidence:.2f} (cutoff {self.max_confidence:.2f})",
                f"Active modalities: {current_window.modalities_present}",
            ]

            return Recommendation(
                id=f"rec-{session_id}-{self.rule_id}-{int(current_window.window_end * 1000)}",
                session_id=session_id,
                timestamp=current_window.window_end,
                condition="Partial Modality Sensor Observation",
                explanation=(
                    f"Activity metrics are currently evaluated with degraded confidence ({current_window.confidence:.2f}). "
                    f"Stream(s) affected: {desc}."
                ),
                suggestion=(
                    "Pedagogical suggestions are operating on partial sensor information. "
                    "Verify physical camera and microphone connections."
                ),
                confidence="Low",
                rule_source=self.rule_id,
                priority="Warning",
                supporting_metrics={
                    "confidence": round(current_window.confidence, 2),
                    "missing_streams": missing_parts,
                },
                supporting_evidence=evidence,
                suggested_action="Verify physical hardware cables and sensor stream status.",
            )
        return None


class ProlongedSilenceRule(BaseRecommendationRule):
    """Detects extended silence intervals while visual presence is active."""

    rule_id = "prolonged_silence"
    name = "Prolonged Classroom Silence"
    description = "Detects extended silence intervals while visual presence is active."

    def __init__(self, min_windows: int = 4, max_audio: float = 5.0, min_visual: float = 50.0) -> None:
        self.min_windows = min_windows
        self.max_audio = max_audio
        self.min_visual = min_visual

    def evaluate(
        self,
        session_id: str,
        current_window: WindowActivityScore,
        history: List[WindowActivityScore],
        context: Optional[Any] = None,
    ) -> Optional[Recommendation]:
        if context and context.is_rule_suppressed(self.rule_id):
            return None

        relevant = history + [current_window]
        if len(relevant) < self.min_windows:
            return None

        recent = relevant[-self.min_windows :]
        if all(
            _to_percentage(w.audio_activity) <= self.max_audio
            and _to_percentage(w.visual_presence) >= self.min_visual
            for w in recent
        ):
            duration = sum(w.window_end - w.window_start for w in recent)
            evidence = [
                f"Audio activity remained below {self.max_audio:.1f}% for {self.min_windows} consecutive windows ({duration:.1f}s)",
                f"Visual presence confirmed active: {sum(_to_percentage(w.visual_presence) for w in recent)/len(recent):.1f}% average",
            ]
            return Recommendation(
                id=f"rec-{session_id}-{self.rule_id}-{int(current_window.window_end * 1000)}",
                session_id=session_id,
                timestamp=current_window.window_end,
                condition="Prolonged Classroom Silence",
                explanation=(
                    f"Zero or negligible acoustic activity recorded across {self.min_windows} "
                    f"consecutive intervals ({duration:.1f}s) despite active visual presence."
                ),
                suggestion=(
                    "Expected during independent reading, quizzes, or quiet work. If currently lecturing, "
                    "consider pausing for open questions or soliciting verbal reactions."
                ),
                confidence="Medium",
                rule_source=self.rule_id,
                priority="Info",
                supporting_metrics={
                    "silence_windows": self.min_windows,
                    "duration_seconds": round(duration, 1),
                    "audio_activity": round(current_window.audio_activity, 1),
                    "visual_presence": round(current_window.visual_presence, 1),
                },
                supporting_evidence=evidence,
                suggested_action="Check if room is engaged in independent work; if lecturing, pause for Q&A.",
            )
        return None


class PoorCameraVisibilityRule(BaseRecommendationRule):
    """Detects camera lighting issues, severe blur, or occlusion."""

    rule_id = "poor_camera_visibility"
    name = "Suboptimal Camera Visibility or Framing"
    description = "Detects camera lighting issues, severe blur, or occlusion."

    def __init__(self, min_confidence: float = 0.50) -> None:
        self.min_confidence = min_confidence

    def evaluate(
        self,
        session_id: str,
        current_window: WindowActivityScore,
        history: List[WindowActivityScore],
        context: Optional[Any] = None,
    ) -> Optional[Recommendation]:
        if context and context.is_rule_suppressed(self.rule_id):
            return None

        # Check if video is present but confidence is degraded
        if "vision" in current_window.modalities_present and current_window.confidence < self.min_confidence:
            evidence = [
                f"Visual signal confidence: {current_window.confidence:.2f} (threshold {self.min_confidence:.2f})",
                f"Visual presence ratio: {_to_percentage(current_window.visual_presence):.1f}%",
            ]
            return Recommendation(
                id=f"rec-{session_id}-{self.rule_id}-{int(current_window.window_end * 1000)}",
                session_id=session_id,
                timestamp=current_window.window_end,
                condition="Suboptimal Camera Visibility or Framing",
                explanation=(
                    f"Camera video confidence has dropped to {current_window.confidence:.2f}, indicating "
                    "potential backlighting, low classroom illumination, or optical blur."
                ),
                suggestion=(
                    "Ensure front lighting is enabled and verify that the lens is clear of obstructions. "
                    "If a projection screen is active, adjust ambient classroom fixtures to reduce lens flare."
                ),
                confidence="Medium",
                rule_source=self.rule_id,
                priority="Warning",
                supporting_metrics={
                    "confidence": round(current_window.confidence, 2),
                    "threshold": self.min_confidence,
                },
                supporting_evidence=evidence,
                suggested_action="Adjust classroom lighting or refocus the camera lens to minimize glare.",
            )
        return None


class SuddenActivityShiftRule(BaseRecommendationRule):
    """Detects sudden, dramatic swings in aggregate classroom activity."""

    rule_id = "sudden_activity_shift"
    name = "Sudden Classroom Activity Shift"
    description = "Detects sudden, dramatic swings in aggregate classroom activity."

    def __init__(self, delta_threshold: float = 40.0) -> None:
        self.delta_threshold = delta_threshold

    def evaluate(
        self,
        session_id: str,
        current_window: WindowActivityScore,
        history: List[WindowActivityScore],
        context: Optional[Any] = None,
    ) -> Optional[Recommendation]:
        if context and context.is_rule_suppressed(self.rule_id):
            return None

        if not history:
            return None

        prev_window = history[-1]
        delta = current_window.activity_score - prev_window.activity_score

        if abs(delta) >= self.delta_threshold:
            shift_type = "abrupt increase" if delta > 0 else "rapid drop"
            evidence = [
                f"Activity score shifted from {prev_window.activity_score:.1f} to {current_window.activity_score:.1f} (Δ = {delta:+.1f})",
                f"Delta exceeded shift threshold ({self.delta_threshold:.1f} points)",
            ]
            return Recommendation(
                id=f"rec-{session_id}-{self.rule_id}-{int(current_window.window_end * 1000)}",
                session_id=session_id,
                timestamp=current_window.window_end,
                condition="Sudden Classroom Activity Shift",
                explanation=(
                    f"A {shift_type} in observable activity of {abs(delta):.1f} points occurred between "
                    f"{prev_window.window_end:.1f}s and {current_window.window_end:.1f}s."
                ),
                suggestion=(
                    "Activity transitions often indicate spontaneous topic shifts, interruptions, or task handoffs. "
                    "Ensure students have clear instructions for the ongoing activity."
                ),
                confidence="High",
                rule_source=self.rule_id,
                priority="Info",
                supporting_metrics={
                    "delta": round(delta, 1),
                    "previous_score": round(prev_window.activity_score, 1),
                    "current_score": round(current_window.activity_score, 1),
                },
                supporting_evidence=evidence,
                suggested_action="Confirm that students understand the objectives for the current segment.",
            )
        return None
