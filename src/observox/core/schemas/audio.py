"""Audio and acoustic analysis domain schemas."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional
import pandas as pd


class NoiseLevel(str, Enum):
    """Estimated background acoustic noise classification."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


@dataclass
class WindowAudioMetric:
    """Acoustic activity metric computed over an individual time window."""

    window_index: int
    timestamp: str
    window_start: float
    window_end: float
    rms_energy: float
    zero_crossing_rate: float
    activity_detected: bool
    noise_level: str
    is_silence: bool

    def to_dict(self) -> Dict[str, Any]:
        """Convert window metric to dictionary representation."""
        return {
            "window_index": self.window_index,
            "timestamp": self.timestamp,
            "window_start": round(self.window_start, 2),
            "window_end": round(self.window_end, 2),
            "rms_energy": round(self.rms_energy, 5),
            "zero_crossing_rate": round(self.zero_crossing_rate, 4),
            "activity_detected": self.activity_detected,
            "noise_level": self.noise_level,
            "is_silence": self.is_silence,
        }


@dataclass
class AudioAnalysisReport:
    """Aggregated acoustic activity report for an entire audio stream or session."""

    total_duration_seconds: float
    window_count: int
    active_window_count: int
    activity_ratio: float
    silence_duration_seconds: float
    mean_rms_energy: float
    mean_zcr: float
    noise_distribution: Dict[str, int] = field(default_factory=dict)
    metrics: List[WindowAudioMetric] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert report to dictionary."""
        return {
            "total_duration_seconds": round(self.total_duration_seconds, 2),
            "window_count": self.window_count,
            "active_window_count": self.active_window_count,
            "activity_ratio": round(self.activity_ratio, 1),
            "silence_duration_seconds": round(self.silence_duration_seconds, 2),
            "mean_rms_energy": round(self.mean_rms_energy, 5),
            "mean_zcr": round(self.mean_zcr, 4),
            "noise_distribution": self.noise_distribution,
            "metrics": [m.to_dict() for m in self.metrics],
        }

    def to_dataframe(self) -> pd.DataFrame:
        """Convert time window metrics into a pandas DataFrame."""
        if not self.metrics:
            return pd.DataFrame(
                columns=[
                    "Window",
                    "Start (s)",
                    "End (s)",
                    "RMS Energy",
                    "ZCR",
                    "Activity Detected",
                    "Noise Level",
                ]
            )

        rows = [
            {
                "Window": m.window_index,
                "Start (s)": round(m.window_start, 1),
                "End (s)": round(m.window_end, 1),
                "RMS Energy": round(m.rms_energy, 4),
                "ZCR": round(m.zero_crossing_rate, 3),
                "Activity Detected": "Active" if m.activity_detected else "Quiet",
                "Noise Level": m.noise_level.capitalize(),
            }
            for m in self.metrics
        ]
        return pd.DataFrame(rows)


@dataclass
class AudioMetric:
    """Persisted database audio window metric."""

    id: int
    session_id: str
    timestamp: float
    window_start: float
    window_end: float
    rms_energy: float
    zero_crossing_rate: float
    activity_detected: bool
    noise_level: str

    def to_dict(self) -> Dict[str, Any]:
        """Convert audio metric to dictionary."""
        return {
            "id": self.id,
            "session_id": self.session_id,
            "timestamp": self.timestamp,
            "window_start": self.window_start,
            "window_end": self.window_end,
            "rms_energy": self.rms_energy,
            "zero_crossing_rate": self.zero_crossing_rate,
            "activity_detected": self.activity_detected,
            "noise_level": self.noise_level,
        }

