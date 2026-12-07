"""Audio quality monitoring, clipping detection, SNR estimation, and recording diagnostics."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any, Dict, List
import numpy as np

from observox.audio.features import compute_rms
from observox.audio.preprocessing import detect_clipping, estimate_noise_floor, sanitize_audio


@dataclass
class AudioQualityReport:
    """Diagnostic report on audio recording health and hardware quality."""

    sample_rate: int
    duration_seconds: float
    mean_rms: float
    noise_floor_rms: float
    estimated_snr_db: float
    clipping_ratio: float
    is_clipping: bool
    is_silent: bool
    is_low_volume: bool
    quality_status: str
    is_acceptable: bool
    warnings: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert report to dictionary."""
        return {
            "sample_rate": self.sample_rate,
            "duration_seconds": round(self.duration_seconds, 2),
            "mean_rms": round(self.mean_rms, 5),
            "noise_floor_rms": round(self.noise_floor_rms, 5),
            "estimated_snr_db": round(self.estimated_snr_db, 1),
            "clipping_ratio": round(self.clipping_ratio, 5),
            "is_clipping": self.is_clipping,
            "is_silent": self.is_silent,
            "is_low_volume": self.is_low_volume,
            "quality_status": self.quality_status,
            "is_acceptable": self.is_acceptable,
            "warnings": list(self.warnings),
            "recommendations": list(self.recommendations),
        }


class AudioQualityAssessor:
    """Evaluates recording stream health, background noise floor, clipping, and volume."""

    def __init__(
        self,
        min_acceptable_snr_db: float = 12.0,
        low_volume_rms_threshold: float = 0.0025,
        silence_rms_threshold: float = 0.0005,
        clipping_threshold: float = 0.99,
    ) -> None:
        """Initialize audio quality assessor.

        Args:
            min_acceptable_snr_db: Minimum Signal-to-Noise Ratio in dB for clear audio.
            low_volume_rms_threshold: Mean RMS below which microphone volume is flagged faint.
            silence_rms_threshold: Mean RMS below which stream is considered completely dead/muted.
            clipping_threshold: Absolute sample amplitude representing digital saturation.
        """
        self.min_snr = min_acceptable_snr_db
        self.low_volume_threshold = low_volume_rms_threshold
        self.silence_threshold = silence_rms_threshold
        self.clipping_threshold = clipping_threshold

    def assess_audio(
        self,
        audio: np.ndarray,
        sample_rate: int = 16000,
    ) -> AudioQualityReport:
        """Perform comprehensive quality evaluation on an audio signal.

        Args:
            audio: 1D or 2D audio sample array.
            sample_rate: Audio sampling rate in Hz.

        Returns:
            AudioQualityReport: Structured quality diagnosis and actionable advice.
        """
        clean = sanitize_audio(audio)
        dur = len(clean) / sample_rate if sample_rate > 0 else 0.0

        if len(clean) == 0:
            return AudioQualityReport(
                sample_rate=sample_rate,
                duration_seconds=0.0,
                mean_rms=0.0,
                noise_floor_rms=0.0,
                estimated_snr_db=0.0,
                clipping_ratio=0.0,
                is_clipping=False,
                is_silent=True,
                is_low_volume=True,
                quality_status="empty",
                is_acceptable=False,
                warnings=["Audio input is completely empty (0 samples)."],
                recommendations=["Ensure microphone is selected and granted OS recording permissions."],
            )

        mean_rms = compute_rms(clean)
        is_silent = mean_rms <= self.silence_threshold
        is_low_volume = (mean_rms < self.low_volume_threshold) and not is_silent

        # 1. Clipping detection
        is_clipping, clip_ratio, _ = detect_clipping(clean, clipping_threshold=self.clipping_threshold)

        # 2. Noise floor & SNR estimation
        noise_floor = estimate_noise_floor(clean)
        if noise_floor > 0 and mean_rms > noise_floor:
            snr_db = 20.0 * math.log10(mean_rms / noise_floor)
        else:
            snr_db = 0.0

        warnings: List[str] = []
        recommendations: List[str] = []
        quality_status = "optimal"
        is_acceptable = True

        if is_silent:
            quality_status = "silent"
            is_acceptable = False
            warnings.append("Microphone input is completely silent or muted.")
            recommendations.append("Check physical microphone mute switch, cable connection, and system input settings.")

        elif is_clipping:
            quality_status = "clipping"
            is_acceptable = False
            warnings.append(f"Audio digital clipping detected ({clip_ratio * 100:.2f}% saturated samples).")
            recommendations.append("Microphone gain is too high. Decrease input level in sound control panel to prevent distortion.")

        elif is_low_volume:
            quality_status = "low_volume"
            warnings.append(f"Audio volume is very faint (Mean RMS: {mean_rms:.5f}).")
            recommendations.append("Increase microphone input volume or position microphone closer to instructor.")

        elif noise_floor >= 0.012 and snr_db < self.min_snr:
            quality_status = "high_noise"
            warnings.append(f"Excessive background noise detected (Estimated SNR: {snr_db:.1f} dB < {self.min_snr:.1f} dB).")
            recommendations.append("Isolate HVAC/fan noise, close classroom doors, or consider using a cardioid directional microphone.")

        return AudioQualityReport(
            sample_rate=sample_rate,
            duration_seconds=dur,
            mean_rms=mean_rms,
            noise_floor_rms=noise_floor,
            estimated_snr_db=snr_db,
            clipping_ratio=clip_ratio,
            is_clipping=is_clipping,
            is_silent=is_silent,
            is_low_volume=is_low_volume,
            quality_status=quality_status,
            is_acceptable=is_acceptable,
            warnings=warnings,
            recommendations=recommendations,
        )
