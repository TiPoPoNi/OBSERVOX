"""Multimodal activity indicator and feature fusion engine.

Combines synchronized visual presence, participant motion, and acoustic activity
into explainable, transparent 0-to-100 classroom activity indicators.
Supports Early Fusion, Late Fusion, Confidence-Aware Fusion, and Missing-Modality Fallback.
Observable behaviors are strictly treated as physical activity proxies, NOT direct
measures of internal cognitive, emotional, comprehension, or motivational states.
"""

from __future__ import annotations

import abc
from typing import Any, Dict, List, Optional, Set, Tuple
import numpy as np

from observox.config.logging_config import get_logger
from observox.core.schemas.fusion import (
    SessionActivityReport,
    SynchronizedWindow,
    WindowActivityScore,
)
from observox.fusion.confidence_fusion import (
    classify_activity_label,
    compute_dynamic_modality_weights,
    compute_modality_agreement,
    rebalance_modality_weights,
)

logger = get_logger("observox.fusion.scoring")


class BaseFusionStrategy(abc.ABC):
    """Abstract base class for multimodal fusion scoring strategies."""

    @abc.abstractmethod
    def evaluate(
        self,
        window: SynchronizedWindow,
        base_w_visual: float,
        base_w_audio: float,
        base_w_movement: float,
    ) -> Tuple[float, float, float, float, float, List[str], str]:
        """Evaluate multimodal window and return component breakdown.

        Returns:
            Tuple: (activity_score, confidence, c_visual, c_audio, c_movement, modalities, strategy_name)
        """
        pass


class EarlyFusionEngine(BaseFusionStrategy):
    """Early fusion strategy: concatenates and normalizes feature vectors before scoring.

    Includes a cross-modal synergy term (visual presence * audio participation)
    to model simultaneous visual and vocal interaction.
    """

    def evaluate(
        self,
        window: SynchronizedWindow,
        base_w_visual: float,
        base_w_audio: float,
        base_w_movement: float,
    ) -> Tuple[float, float, float, float, float, List[str], str]:
        modalities: List[str] = []
        if window.has_visual_data:
            modalities.append("vision")
        if window.has_audio_data:
            modalities.append("audio")

        if not modalities:
            return 0.0, 0.0, 0.0, 0.0, 0.0, [], "early"

        v_presence = min(1.0, max(0.0, window.visual_presence_ratio)) if window.has_visual_data else 0.0
        v_motion = min(1.0, max(0.0, window.movement_level)) if window.has_visual_data else 0.0
        a_activity = min(1.0, max(0.0, window.audio_activity_ratio)) if window.has_audio_data else 0.0

        if window.has_visual_data and window.has_audio_data:
            tot = base_w_visual + base_w_audio + base_w_movement
            w_v = base_w_visual / tot
            w_a = base_w_audio / tot
            w_m = base_w_movement / tot

            # Cross-modal synergy boost: small boost when both modalities are simultaneously active
            synergy = 0.05 * (v_presence * a_activity)
            raw_v = (w_v * v_presence) + (0.5 * synergy)
            raw_a = (w_a * a_activity) + (0.5 * synergy)
            raw_m = w_m * v_motion

            c_v = raw_v * 100.0
            c_a = raw_a * 100.0
            c_m = raw_m * 100.0
            score = min(100.0, max(0.0, c_v + c_a + c_m))
            conf = min(1.0, max(0.5, window.mean_detection_confidence if window.mean_detection_confidence > 0 else 0.8))
            return score, conf, c_v, c_a, c_m, modalities, "early"

        elif window.has_visual_data and not window.has_audio_data:
            tot = base_w_visual + base_w_movement
            w_v = (base_w_visual / tot) if tot > 0 else 0.70
            w_m = (base_w_movement / tot) if tot > 0 else 0.30
            c_v = w_v * v_presence * 100.0
            c_m = w_m * v_motion * 100.0
            score = min(100.0, max(0.0, c_v + c_m))
            conf = 0.65 * (window.mean_detection_confidence if window.mean_detection_confidence > 0 else 0.80)
            return score, conf, c_v, 0.0, c_m, modalities, "early"

        else:  # Audio only
            score = a_activity * 100.0
            return score, 0.55, 0.0, score, 0.0, modalities, "early"


class LateFusionEngine(BaseFusionStrategy):
    """Late fusion strategy: evaluates modality-specific scores before linear combination."""

    def evaluate(
        self,
        window: SynchronizedWindow,
        base_w_visual: float,
        base_w_audio: float,
        base_w_movement: float,
    ) -> Tuple[float, float, float, float, float, List[str], str]:
        modalities: List[str] = []
        if window.has_visual_data:
            modalities.append("vision")
        if window.has_audio_data:
            modalities.append("audio")

        if not modalities:
            return 0.0, 0.0, 0.0, 0.0, 0.0, [], "late"

        v_presence = min(1.0, max(0.0, window.visual_presence_ratio)) if window.has_visual_data else 0.0
        v_motion = min(1.0, max(0.0, window.movement_level)) if window.has_visual_data else 0.0
        a_activity = min(1.0, max(0.0, window.audio_activity_ratio)) if window.has_audio_data else 0.0

        if window.has_visual_data and window.has_audio_data:
            # Step 1: Modality specific evaluation
            v_subtot = base_w_visual + base_w_movement
            w_v_sub = (base_w_visual / v_subtot) if v_subtot > 0 else 0.67
            w_m_sub = (base_w_movement / v_subtot) if v_subtot > 0 else 0.33
            visual_score = (w_v_sub * v_presence + w_m_sub * v_motion) * 100.0
            audio_score = a_activity * 100.0

            # Step 2: Late combination
            vis_global_weight = (base_w_visual + base_w_movement) / (base_w_visual + base_w_movement + base_w_audio)
            aud_global_weight = base_w_audio / (base_w_visual + base_w_movement + base_w_audio)

            c_v = vis_global_weight * w_v_sub * v_presence * 100.0
            c_m = vis_global_weight * w_m_sub * v_motion * 100.0
            c_a = aud_global_weight * audio_score

            score = min(100.0, max(0.0, (vis_global_weight * visual_score) + (aud_global_weight * audio_score)))
            conf = min(1.0, max(0.5, window.mean_detection_confidence if window.mean_detection_confidence > 0 else 0.8))
            return score, conf, c_v, c_a, c_m, modalities, "late"

        elif window.has_visual_data and not window.has_audio_data:
            tot = base_w_visual + base_w_movement
            w_v = (base_w_visual / tot) if tot > 0 else 0.70
            w_m = (base_w_movement / tot) if tot > 0 else 0.30
            c_v = w_v * v_presence * 100.0
            c_m = w_m * v_motion * 100.0
            score = min(100.0, max(0.0, c_v + c_m))
            conf = 0.65 * (window.mean_detection_confidence if window.mean_detection_confidence > 0 else 0.80)
            return score, conf, c_v, 0.0, c_m, modalities, "late"

        else:  # Audio only
            score = a_activity * 100.0
            return score, 0.55, 0.0, score, 0.0, modalities, "late"


class ConfidenceAwareFusionEngine(BaseFusionStrategy):
    """Confidence-aware fusion strategy: dynamically re-weights modalities according to signal health.

    When lighting is poor or video is blurred, weights smoothly shift to audio.
    When acoustic noise or clipping occurs, weights smoothly shift to visual.
    """

    def evaluate(
        self,
        window: SynchronizedWindow,
        base_w_visual: float,
        base_w_audio: float,
        base_w_movement: float,
    ) -> Tuple[float, float, float, float, float, List[str], str]:
        modalities: List[str] = []
        if window.has_visual_data:
            modalities.append("vision")
        if window.has_audio_data:
            modalities.append("audio")

        if not modalities:
            return 0.0, 0.0, 0.0, 0.0, 0.0, [], "confidence_aware"

        norm_vis = min(1.0, max(0.0, window.visual_presence_ratio)) if window.has_visual_data else 0.0
        norm_mov = min(1.0, max(0.0, window.movement_level)) if window.has_visual_data else 0.0
        norm_aud = min(1.0, max(0.0, window.audio_activity_ratio)) if window.has_audio_data else 0.0

        # Calculate dynamic quality-adjusted weights
        w_v, w_a, w_m, confidence = compute_dynamic_modality_weights(
            has_visual=window.has_visual_data,
            has_audio=window.has_audio_data,
            base_w_visual=base_w_visual,
            base_w_audio=base_w_audio,
            base_w_movement=base_w_movement,
            visual_quality=window.visual_quality_score,
            audio_quality=max(0.2, min(1.0, window.audio_snr_db / 20.0 * (1.0 - window.audio_clipping_ratio))),
            mean_detection_confidence=window.mean_detection_confidence,
        )

        c_v = w_v * norm_vis * 100.0
        c_a = w_a * norm_aud * 100.0
        c_m = w_m * norm_mov * 100.0

        activity_score = min(100.0, max(0.0, c_v + c_a + c_m))
        return activity_score, confidence, c_v, c_a, c_m, modalities, "confidence_aware"


class MultimodalFusionEngine:
    """Primary Multimodal Activity Indicator and Fusion Engine.

    Coordinates temporal scoring, confidence re-balancing, explainability summaries,
    and side-by-side strategy comparisons.
    """

    def __init__(
        self,
        weight_visual_presence: float = 0.40,
        weight_audio_activity: float = 0.40,
        weight_movement: float = 0.20,
        low_activity_threshold: float = 30.0,
        high_activity_threshold: float = 70.0,
        min_confidence_threshold: float = 0.30,
        strategy: str = "confidence_aware",
    ) -> None:
        """Initialize the multimodal fusion scoring engine.

        Args:
            weight_visual_presence: Weight for visual presence ratio (default: 0.40).
            weight_audio_activity: Weight for audio activity ratio (default: 0.40).
            weight_movement: Weight for participant movement level (default: 0.20).
            low_activity_threshold: Boundary below which label is 'Low observed activity'.
            high_activity_threshold: Boundary above which label is 'High observed activity'.
            min_confidence_threshold: Minimum confidence required before flagging 'Insufficient data'.
            strategy: Fusion method to use ('confidence_aware', 'early', or 'late').
        """
        self.w_visual = max(0.0, weight_visual_presence)
        self.w_audio = max(0.0, weight_audio_activity)
        self.w_movement = max(0.0, weight_movement)

        self.low_threshold = low_activity_threshold
        self.high_threshold = high_activity_threshold
        self.min_confidence = min_confidence_threshold
        self.strategy_name = strategy.lower().strip()

        self._strategies: Dict[str, BaseFusionStrategy] = {
            "early": EarlyFusionEngine(),
            "late": LateFusionEngine(),
            "confidence_aware": ConfidenceAwareFusionEngine(),
        }

    def classify_label(self, score: float, confidence: float) -> str:
        """Map score and confidence to transparent activity label."""
        return classify_activity_label(
            score=score,
            confidence=confidence,
            low_threshold=self.low_threshold,
            high_threshold=self.high_threshold,
            min_confidence=self.min_confidence,
        )

    def _generate_explanation(
        self,
        score: float,
        confidence: float,
        label: str,
        c_v: float,
        c_a: float,
        c_m: float,
        modality_agreement: float,
        strategy: str,
        modalities: List[str],
    ) -> str:
        """Generate a mathematically clear, epistemologically safe explanation string."""
        if not modalities or confidence < self.min_confidence:
            return "Insufficient sensor data to establish reliable multimodal activity."

        parts = []
        if "vision" in modalities:
            parts.append(f"Visual Presence (+{c_v:.1f} pts)")
            parts.append(f"Motion (+{c_m:.1f} pts)")
        if "audio" in modalities:
            parts.append(f"Acoustic Participation (+{c_a:.1f} pts)")

        comp_str = ", ".join(parts)
        return (
            f"Classroom Activity Index: {score:.1f}/100 ({label}, confidence: {int(confidence*100)}%). "
            f"Constituent breakdown: {comp_str}. Modality agreement: {int(modality_agreement*100)}%. "
            f"Strategy: {strategy}. Note: Observable physical proxy; does not infer internal cognitive state."
        )

    def score_window(
        self,
        window: SynchronizedWindow,
        strategy_override: Optional[str] = None,
    ) -> WindowActivityScore:
        """Calculate explainable multimodal activity score for a single synchronized window.

        Args:
            window: Input SynchronizedWindow containing visual and audio metrics.
            strategy_override: Optional override for fusion strategy ('confidence_aware', 'early', 'late').

        Returns:
            WindowActivityScore: Structured score with component breakdown and confidence.
        """
        strat_key = (strategy_override or self.strategy_name).lower().strip()
        strat = self._strategies.get(strat_key, self._strategies["confidence_aware"])

        score, conf, c_v, c_a, c_m, modalities, used_strat = strat.evaluate(
            window=window,
            base_w_visual=self.w_visual,
            base_w_audio=self.w_audio,
            base_w_movement=self.w_movement,
        )

        norm_vis = min(1.0, max(0.0, window.visual_presence_ratio)) if window.has_visual_data else 0.0
        norm_mov = min(1.0, max(0.0, window.movement_level)) if window.has_visual_data else 0.0
        norm_aud = min(1.0, max(0.0, window.audio_activity_ratio)) if window.has_audio_data else 0.0

        label = self.classify_label(score, conf)
        agreement = compute_modality_agreement(norm_vis, norm_aud) if (window.has_visual_data and window.has_audio_data) else 1.0

        explanation = self._generate_explanation(
            score=score,
            confidence=conf,
            label=label,
            c_v=c_v,
            c_a=c_a,
            c_m=c_m,
            modality_agreement=agreement,
            strategy=used_strat,
            modalities=modalities,
        )

        # Discussion activity estimate: proportional to acoustic activity when visual presence is confirmed
        discussion_est = round((norm_aud * 0.7 + (norm_vis * norm_aud) * 0.3) * 100.0, 1)

        return WindowActivityScore(
            window_index=window.window_index,
            window_start=window.window_start,
            window_end=window.window_end,
            visual_presence=norm_vis,
            audio_activity=norm_aud,
            movement_level=norm_mov,
            activity_score=score,
            confidence=conf,
            label=label,
            modalities_present=modalities,
            visual_contribution=c_v,
            audio_contribution=c_a,
            movement_contribution=c_m,
            classroom_activity_index=score,
            visual_observation_coverage=round(norm_vis * 100.0, 1),
            acoustic_activity_index=round(norm_aud * 100.0, 1),
            discussion_activity_estimate=discussion_est,
            modality_agreement=agreement,
            overall_signal_confidence=conf,
            contributing_modalities=list(modalities),
            missing_modalities=sorted(list({"vision", "audio"} - set(modalities))),
            fusion_strategy=used_strat,
            explanation=explanation,
        )

    def compare_strategies(
        self,
        window: SynchronizedWindow,
    ) -> Dict[str, WindowActivityScore]:
        """Evaluate an identical synchronized window under Early, Late, and Confidence-Aware strategies.

        Args:
            window: Input SynchronizedWindow instance.

        Returns:
            Dict[str, WindowActivityScore]: Mapping from strategy name to evaluated score.
        """
        return {
            "early": self.score_window(window, strategy_override="early"),
            "late": self.score_window(window, strategy_override="late"),
            "confidence_aware": self.score_window(window, strategy_override="confidence_aware"),
        }

    def score_session(
        self,
        windows: List[SynchronizedWindow],
    ) -> SessionActivityReport:
        """Score an entire sequence of synchronized windows and summarize session activity.

        Args:
            windows: Sequence of SynchronizedWindow instances.

        Returns:
            SessionActivityReport: Session-level aggregated activity profile.
        """
        if not windows:
            return SessionActivityReport(
                total_windows=0,
                mean_activity_score=0.0,
                mean_confidence=0.0,
                overall_label="Insufficient data",
                active_modalities=[],
                window_scores=[],
                mean_modality_agreement=1.0,
                fusion_strategy=self.strategy_name,
            )

        scores = [self.score_window(w) for w in windows]

        valid_scores = [s.activity_score for s in scores if s.confidence >= self.min_confidence]
        mean_score = float(np.mean(valid_scores)) if valid_scores else 0.0
        mean_conf = float(np.mean([s.confidence for s in scores])) if scores else 0.0

        overall_label = self.classify_label(mean_score, mean_conf)

        active_mods: Set[str] = set()
        for s in scores:
            active_mods.update(s.modalities_present)

        agreements = [s.modality_agreement for s in scores]
        mean_agreement = float(np.mean(agreements)) if agreements else 1.0

        sensor_warning = None
        if "vision" not in active_mods and "audio" in active_mods:
            sensor_warning = "Visual sensor stream was completely absent; session scored exclusively on acoustics."
        elif "audio" not in active_mods and "vision" in active_mods:
            sensor_warning = "Acoustic sensor stream was completely absent; session scored exclusively on vision/motion."
        elif not active_mods:
            sensor_warning = "Both visual and acoustic streams were absent."

        return SessionActivityReport(
            total_windows=len(scores),
            mean_activity_score=round(mean_score, 1),
            mean_confidence=round(mean_conf, 2),
            overall_label=overall_label,
            active_modalities=sorted(list(active_mods)),
            window_scores=scores,
            mean_modality_agreement=round(mean_agreement, 3),
            fusion_strategy=self.strategy_name,
            sensor_health_warning=sensor_warning,
        )
