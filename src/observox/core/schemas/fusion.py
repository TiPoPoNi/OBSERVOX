"""Multimodal fusion, feature contracts, and scoring schemas.

Provides typed, observable feature contracts and explainable activity indicator schemas.
Observable behaviors are strictly treated as physical activity proxies, NOT direct
measures of internal cognitive, emotional, comprehension, or motivational states.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import pandas as pd


@dataclass
class ModalityFeatureContract:
    """Standardized contract for an extracted feature from any sensor modality.

    Ensures every feature is accompanied by temporal bounds, confidence metrics,
    modality provenance, and validity flags.
    """

    modality: str  # "vision" | "audio" | "motion"
    name: str  # e.g., "visual_presence", "movement_level", "rms_energy", "vad_speech_ratio"
    timestamp: float
    window_start: float
    window_end: float
    value: float
    confidence: float = 1.0  # Quality/reliability of the measurement [0.0, 1.0]
    is_valid: bool = True
    quality_flags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert feature contract to dictionary."""
        return {
            "modality": self.modality,
            "name": self.name,
            "timestamp": round(self.timestamp, 3),
            "window_start": round(self.window_start, 3),
            "window_end": round(self.window_end, 3),
            "value": round(self.value, 4),
            "confidence": round(self.confidence, 3),
            "is_valid": self.is_valid,
            "quality_flags": list(self.quality_flags),
            "metadata": dict(self.metadata),
        }


@dataclass
class SynchronizedWindow:
    """Synchronized visual and acoustic feature snapshot for an individual time window."""

    window_index: int
    window_start: float
    window_end: float

    # Visual modality indicators
    has_visual_data: bool = False
    face_count: float = 0.0
    visual_presence_ratio: float = 0.0
    movement_distance: float = 0.0
    movement_level: float = 0.0  # Normalized [0.0, 1.0]
    mean_detection_confidence: float = 0.0
    frame_count: int = 0

    # Audio modality indicators
    has_audio_data: bool = False
    rms_energy: float = 0.0
    zero_crossing_rate: float = 0.0
    audio_activity_ratio: float = 0.0
    silence_ratio: float = 0.0
    noise_level: str = "low"

    # Quality & Synchronization Diagnostics
    clock_offset: float = 0.0  # Measured or calibrated temporal offset (seconds)
    track_continuity: float = 1.0  # Consistency of participant tracks [0.0, 1.0]
    visual_quality_score: float = 1.0  # Combined blur and illumination metric [0.0, 1.0]
    audio_snr_db: float = 20.0  # Estimated signal-to-noise ratio in decibels
    audio_clipping_ratio: float = 0.0  # Percentage of digital samples clipped [0.0, 1.0]
    vad_speech_confidence: float = 1.0  # Voice activity detector confidence [0.0, 1.0]
    quality_alerts: List[str] = field(default_factory=list)
    feature_contracts: List[ModalityFeatureContract] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert synchronized window state to dictionary."""
        return {
            "window_index": self.window_index,
            "window_start": round(self.window_start, 2),
            "window_end": round(self.window_end, 2),
            "has_visual_data": self.has_visual_data,
            "face_count": round(self.face_count, 1),
            "visual_presence_ratio": round(self.visual_presence_ratio, 3),
            "movement_distance": round(self.movement_distance, 1),
            "movement_level": round(self.movement_level, 3),
            "mean_detection_confidence": round(self.mean_detection_confidence, 3),
            "frame_count": self.frame_count,
            "has_audio_data": self.has_audio_data,
            "rms_energy": round(self.rms_energy, 4),
            "zero_crossing_rate": round(self.zero_crossing_rate, 3),
            "audio_activity_ratio": round(self.audio_activity_ratio, 3),
            "silence_ratio": round(self.silence_ratio, 3),
            "noise_level": self.noise_level,
            "clock_offset": round(self.clock_offset, 3),
            "track_continuity": round(self.track_continuity, 3),
            "visual_quality_score": round(self.visual_quality_score, 3),
            "audio_snr_db": round(self.audio_snr_db, 1),
            "audio_clipping_ratio": round(self.audio_clipping_ratio, 4),
            "vad_speech_confidence": round(self.vad_speech_confidence, 3),
            "quality_alerts": list(self.quality_alerts),
        }


@dataclass
class WindowActivityScore:
    """Evaluated multimodal activity score for an individual time window.

    Maintains full backward compatibility with previous versions while adding
    measurable indicators, modality agreement, dynamic fusion strategies, and
    epistemological safeguards.
    """

    window_index: int
    window_start: float
    window_end: float

    # Observable Normalized Signals [0.0, 1.0]
    visual_presence: float
    audio_activity: float
    movement_level: float

    # Resulting Aggregate Metrics
    activity_score: float  # 0.0 to 100.0 (Legacy property name)
    confidence: float  # 0.0 to 1.0 (Legacy property name)
    label: str  # "Low observed activity", "Moderate observed activity", etc.

    # Available Modalities
    modalities_present: List[str]

    # Explainability Component Contributions (sum to activity_score)
    visual_contribution: float
    audio_contribution: float
    movement_contribution: float

    # Measurable Indicators & Explainability (Phase 4 Additions)
    classroom_activity_index: float = 0.0  # 0.0 to 100.0 (Preferred primary name)
    visual_observation_coverage: float = 0.0  # 0.0 to 100.0
    acoustic_activity_index: float = 0.0  # 0.0 to 100.0
    discussion_activity_estimate: float = 0.0  # 0.0 to 100.0
    modality_agreement: float = 1.0  # Agreement between visual and acoustic signals [0.0, 1.0]
    overall_signal_confidence: float = 1.0  # Quality-weighted signal confidence [0.0, 1.0]
    contributing_modalities: List[str] = field(default_factory=list)
    missing_modalities: List[str] = field(default_factory=list)
    fusion_strategy: str = "confidence_aware"  # "confidence_aware" | "early" | "late"
    explanation: str = ""
    epistemic_disclaimer: str = (
        "Observable physical behavior proxy only. Does not infer internal cognitive, "
        "affective, comprehension, or motivational states."
    )

    def __post_init__(self) -> None:
        """Synchronize aliases and default indicator values."""
        if self.classroom_activity_index == 0.0 and self.activity_score > 0.0:
            self.classroom_activity_index = self.activity_score
        elif self.activity_score == 0.0 and self.classroom_activity_index > 0.0:
            self.activity_score = self.classroom_activity_index

        if not self.contributing_modalities and self.modalities_present:
            self.contributing_modalities = list(self.modalities_present)

        if self.visual_observation_coverage == 0.0 and self.visual_presence > 0.0:
            self.visual_observation_coverage = round(self.visual_presence * 100.0, 1)

        if self.acoustic_activity_index == 0.0 and self.audio_activity > 0.0:
            self.acoustic_activity_index = round(self.audio_activity * 100.0, 1)

        if self.overall_signal_confidence == 1.0 and self.confidence != 1.0:
            self.overall_signal_confidence = self.confidence

        if not self.missing_modalities:
            all_mods = {"vision", "audio"}
            self.missing_modalities = sorted(list(all_mods - set(self.modalities_present)))

    def to_dict(self) -> Dict[str, Any]:
        """Convert score object to structured dictionary."""
        return {
            "window_index": self.window_index,
            "window_start": round(self.window_start, 2),
            "window_end": round(self.window_end, 2),
            "visual_presence": round(self.visual_presence, 3),
            "audio_activity": round(self.audio_activity, 3),
            "movement_level": round(self.movement_level, 3),
            "activity_score": round(self.activity_score, 1),
            "confidence": round(self.confidence, 2),
            "label": self.label,
            "modalities_present": list(self.modalities_present),
            "contributions": {
                "visual": round(self.visual_contribution, 1),
                "audio": round(self.audio_contribution, 1),
                "movement": round(self.movement_contribution, 1),
            },
            # Phase 4 Advanced Indicator Properties
            "classroom_activity_index": round(self.classroom_activity_index, 1),
            "visual_observation_coverage": round(self.visual_observation_coverage, 1),
            "acoustic_activity_index": round(self.acoustic_activity_index, 1),
            "discussion_activity_estimate": round(self.discussion_activity_estimate, 1),
            "modality_agreement": round(self.modality_agreement, 3),
            "overall_signal_confidence": round(self.overall_signal_confidence, 3),
            "contributing_modalities": list(self.contributing_modalities),
            "missing_modalities": list(self.missing_modalities),
            "fusion_strategy": self.fusion_strategy,
            "explanation": self.explanation,
            "epistemic_disclaimer": self.epistemic_disclaimer,
        }


@dataclass
class SessionActivityReport:
    """Aggregated multimodal activity profile for an entire session."""

    total_windows: int
    mean_activity_score: float
    mean_confidence: float
    overall_label: str
    active_modalities: List[str]
    window_scores: List[WindowActivityScore] = field(default_factory=list)
    mean_modality_agreement: float = 1.0
    fusion_strategy: str = "confidence_aware"
    sensor_health_warning: Optional[str] = None

    def __post_init__(self) -> None:
        """Compute mean modality agreement if window scores are available."""
        if self.window_scores and self.mean_modality_agreement == 1.0:
            agreements = [s.modality_agreement for s in self.window_scores]
            self.mean_modality_agreement = round(float(sum(agreements) / len(agreements)), 3)

    def to_dict(self) -> Dict[str, Any]:
        """Convert session report to dictionary."""
        return {
            "total_windows": self.total_windows,
            "mean_activity_score": round(self.mean_activity_score, 1),
            "classroom_activity_index": round(self.mean_activity_score, 1),
            "mean_confidence": round(self.mean_confidence, 2),
            "overall_label": self.overall_label,
            "active_modalities": list(self.active_modalities),
            "mean_modality_agreement": round(self.mean_modality_agreement, 3),
            "fusion_strategy": self.fusion_strategy,
            "sensor_health_warning": self.sensor_health_warning,
            "window_scores": [s.to_dict() for s in self.window_scores],
        }

    def to_dataframe(self) -> pd.DataFrame:
        """Convert window scores into a tabular pandas DataFrame."""
        if not self.window_scores:
            return pd.DataFrame(
                columns=[
                    "Window",
                    "Start (s)",
                    "End (s)",
                    "Activity Score",
                    "Label",
                    "Confidence",
                    "Visual Presence",
                    "Audio Activity",
                    "Movement",
                    "Modality Agreement",
                    "Strategy",
                ]
            )

        rows = [
            {
                "Window": s.window_index,
                "Start (s)": round(s.window_start, 1),
                "End (s)": round(s.window_end, 1),
                "Activity Score": round(s.activity_score, 1),
                "Label": s.label,
                "Confidence": f"{int(s.confidence * 100)}%",
                "Visual Presence": f"{int(s.visual_presence * 100)}%",
                "Audio Activity": f"{int(s.audio_activity * 100)}%",
                "Movement": f"{int(s.movement_level * 100)}%",
                "Modality Agreement": f"{int(s.modality_agreement * 100)}%",
                "Strategy": s.fusion_strategy,
            }
            for s in self.window_scores
        ]
        return pd.DataFrame(rows)


@dataclass
class FusionMetric:
    """Database record for a persisted multimodal fusion score."""

    id: int
    session_id: str
    window_start: float
    window_end: float
    visual_presence: float
    audio_activity: float
    movement_level: float
    activity_score: float
    confidence: float
    label: str

    def to_dict(self) -> Dict[str, Any]:
        """Convert fusion metric to dictionary."""
        return {
            "id": self.id,
            "session_id": self.session_id,
            "window_start": self.window_start,
            "window_end": self.window_end,
            "visual_presence": self.visual_presence,
            "audio_activity": self.audio_activity,
            "movement_level": self.movement_level,
            "activity_score": self.activity_score,
            "confidence": self.confidence,
            "label": self.label,
        }
