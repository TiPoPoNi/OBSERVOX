"""Audio feature extraction and classroom acoustic activity analyzer.

Computes Root Mean Square (RMS) energy, Zero-Crossing Rate (ZCR), Voice Activity Detection (VAD),
speech segment timestamps, silence estimation, noise levels, and recording quality diagnostics.
Does NOT perform speech recognition, speaker identification, or audio biometric profiling.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np

from observox.audio.discussion import DiscussionActivityAnalyzer, DiscussionActivityReport
from observox.audio.features import classify_noise_level, compute_rms, compute_zcr
from observox.audio.preprocessing import sanitize_audio
from observox.audio.quality import AudioQualityAssessor, AudioQualityReport
from observox.audio.vad import SpeechSegment, VoiceActivityDetector
from observox.config.logging_config import get_logger
from observox.core.schemas.audio import AudioAnalysisReport, WindowAudioMetric

logger = get_logger("observox.audio.analyzer")


class AudioAnalyzer:
    """Analyzes classroom audio signals for activity, noise levels, speech segments, and quality."""

    def __init__(
        self,
        sample_rate: int = 16000,
        window_duration_seconds: float = 5.0,
        rms_activity_threshold: float = 0.015,
        zcr_activity_threshold: float = 0.04,
        silence_threshold: float = 0.005,
        high_noise_threshold: float = 0.12,
    ) -> None:
        """Initialize AudioAnalyzer with configurable acoustic thresholds.

        Args:
            sample_rate: Expected audio sample rate in Hz (default: 16,000 Hz).
            window_duration_seconds: Time slice length per window in seconds.
            rms_activity_threshold: Minimum RMS energy to flag presence of acoustic activity.
            zcr_activity_threshold: Minimum Zero-Crossing Rate to flag voice-like frequency content.
            silence_threshold: Upper RMS bound for classifying an interval as silence.
            high_noise_threshold: Lower RMS bound for classifying an interval as high noise.
        """
        self.sample_rate = sample_rate
        self.window_duration = window_duration_seconds
        self.rms_threshold = rms_activity_threshold
        self.zcr_threshold = zcr_activity_threshold
        self.silence_threshold = silence_threshold
        self.high_noise_threshold = high_noise_threshold

        # Specialized sub-analyzers
        self.vad = VoiceActivityDetector(sample_rate=sample_rate)
        self.quality_assessor = AudioQualityAssessor()
        self.discussion_analyzer = DiscussionActivityAnalyzer(sample_rate=sample_rate)

    @staticmethod
    def compute_rms(signal: np.ndarray) -> float:
        """Calculate Root Mean Square (RMS) energy."""
        return compute_rms(signal)

    @staticmethod
    def compute_zcr(signal: np.ndarray) -> float:
        """Calculate normalized Zero-Crossing Rate (ZCR)."""
        return compute_zcr(signal)

    def classify_noise_level(self, rms: float) -> str:
        """Classify acoustic noise amplitude into low, moderate, or high."""
        return classify_noise_level(
            rms,
            high_noise_threshold=self.high_noise_threshold,
            moderate_noise_threshold=self.rms_threshold,
        )

    def analyze_window(
        self,
        samples: np.ndarray,
        window_start: float,
        window_end: float,
        window_idx: int,
    ) -> WindowAudioMetric:
        """Analyze a single audio window.

        Args:
            samples: Audio samples for this window.
            window_start: Start timestamp in seconds.
            window_end: End timestamp in seconds.
            window_idx: 1-based sequential window index.

        Returns:
            WindowAudioMetric: Structured metrics for the window.
        """
        clean_samples = sanitize_audio(samples)
        rms = self.compute_rms(clean_samples)
        zcr = self.compute_zcr(clean_samples)

        is_silence = rms <= self.silence_threshold
        noise = self.classify_noise_level(rms)

        # Activity detected when acoustic energy and frequency variation exceed thresholds
        activity_detected = bool(rms >= self.rms_threshold and zcr >= self.zcr_threshold)
        timestamp_iso = datetime.now(timezone.utc).isoformat()

        return WindowAudioMetric(
            window_index=window_idx,
            timestamp=timestamp_iso,
            window_start=window_start,
            window_end=window_end,
            rms_energy=rms,
            zero_crossing_rate=zcr,
            activity_detected=activity_detected,
            noise_level=noise,
            is_silence=is_silence,
        )

    def analyze_audio_signal(
        self,
        signal: np.ndarray,
        sample_rate: Optional[int] = None,
        start_offset: float = 0.0,
    ) -> AudioAnalysisReport:
        """Divide continuous audio signal into time windows and compute metric timeline.

        Args:
            signal: 1D mono audio array.
            sample_rate: Audio sample rate (defaults to self.sample_rate).
            start_offset: Initial timestamp offset in seconds.

        Returns:
            AudioAnalysisReport: Complete metric timeline and aggregated summary.
        """
        sr = sample_rate or self.sample_rate
        clean_signal = sanitize_audio(signal)
        total_samples = len(clean_signal)
        total_duration = total_samples / sr if sr > 0 else 0.0

        if total_samples == 0:
            return AudioAnalysisReport(
                total_duration_seconds=0.0,
                window_count=0,
                active_window_count=0,
                activity_ratio=0.0,
                silence_duration_seconds=0.0,
                mean_rms_energy=0.0,
                mean_zcr=0.0,
                noise_distribution={"low": 0, "moderate": 0, "high": 0},
                metrics=[],
            )

        window_size_samples = int(self.window_duration * sr)
        metrics: List[WindowAudioMetric] = []
        noise_dist = {"low": 0, "moderate": 0, "high": 0}

        cur_sample = 0
        window_idx = 1

        while cur_sample < total_samples:
            end_sample = min(total_samples, cur_sample + window_size_samples)
            slice_samples = clean_signal[cur_sample:end_sample]

            w_start = start_offset + (cur_sample / sr)
            w_end = start_offset + (end_sample / sr)

            metric = self.analyze_window(
                samples=slice_samples,
                window_start=w_start,
                window_end=w_end,
                window_idx=window_idx,
            )
            metrics.append(metric)

            noise_dist[metric.noise_level] = noise_dist.get(metric.noise_level, 0) + 1

            cur_sample += window_size_samples
            window_idx += 1

        active_count = sum(1 for m in metrics if m.activity_detected)
        silence_dur = sum((m.window_end - m.window_start) for m in metrics if m.is_silence)
        mean_rms = float(np.mean([m.rms_energy for m in metrics])) if metrics else 0.0
        mean_zcr = float(np.mean([m.zero_crossing_rate for m in metrics])) if metrics else 0.0
        ratio = (active_count / len(metrics) * 100.0) if metrics else 0.0

        return AudioAnalysisReport(
            total_duration_seconds=total_duration,
            window_count=len(metrics),
            active_window_count=active_count,
            activity_ratio=ratio,
            silence_duration_seconds=silence_dur,
            mean_rms_energy=mean_rms,
            mean_zcr=mean_zcr,
            noise_distribution=noise_dist,
            metrics=metrics,
        )

    def extract_speech_segments(
        self,
        audio: np.ndarray,
        start_offset: float = 0.0,
    ) -> List[SpeechSegment]:
        """Extract continuous speech segments via Voice Activity Detection."""
        return self.vad.extract_speech_segments(audio, start_offset=start_offset)

    def assess_recording_quality(
        self,
        audio: np.ndarray,
    ) -> AudioQualityReport:
        """Evaluate recording quality, clipping, SNR, and microphone health."""
        return self.quality_assessor.assess_audio(audio, sample_rate=self.sample_rate)

    def analyze_discussion_dynamics(
        self,
        audio: np.ndarray,
    ) -> DiscussionActivityReport:
        """Analyze turn-taking opportunities and classroom speech distribution."""
        return self.discussion_analyzer.analyze_discussion(audio)

    @staticmethod
    def generate_synthetic_audio(
        duration_seconds: float = 30.0,
        sample_rate: int = 16000,
        signal_type: str = "classroom_lecture",
    ) -> np.ndarray:
        """Generate synthetic audio signals for testing and demonstration."""
        num_samples = int(duration_seconds * sample_rate)
        t = np.linspace(0.0, duration_seconds, num_samples, endpoint=False)

        if signal_type == "silence":
            return np.random.normal(0, 0.0005, num_samples).astype(np.float32)

        elif signal_type == "sine_tone":
            return (0.2 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)

        elif signal_type == "high_noise":
            noise = np.random.normal(0, 0.22, num_samples)
            return np.clip(noise, -1.0, 1.0).astype(np.float32)

        elif signal_type == "clipping":
            # Highly amplified signal causing severe clipping
            clean = 1.8 * np.sin(2 * np.pi * 220 * t)
            return np.clip(clean, -1.0, 1.0).astype(np.float32)

        elif signal_type == "discussion":
            # Multiple alternating speech bursts with conversational pauses
            sig = np.random.normal(0, 0.002, num_samples).astype(np.float32)
            # Burst 1: 2s to 5s
            b1_start, b1_end = int(2.0 * sample_rate), int(5.0 * sample_rate)
            t1 = t[b1_start:b1_end]
            sig[b1_start:b1_end] += (0.08 * np.sin(2 * np.pi * 200 * t1) + 0.04 * np.sin(2 * np.pi * 400 * t1)).astype(np.float32)

            # Pause from 5s to 6s (1.0s turn opportunity)
            # Burst 2: 6s to 9s
            b2_start, b2_end = int(6.0 * sample_rate), int(9.0 * sample_rate)
            t2 = t[b2_start:b2_end]
            sig[b2_start:b2_end] += (0.09 * np.sin(2 * np.pi * 280 * t2) + 0.05 * np.sin(2 * np.pi * 560 * t2)).astype(np.float32)

            return np.clip(sig, -1.0, 1.0)

        else:
            signal = np.zeros(num_samples, dtype=np.float32)
            signal += np.random.normal(0, 0.002, num_samples).astype(np.float32)

            cycle_duration = 10.0
            cycle_samples = int(cycle_duration * sample_rate)
            speech_samples = int(6.0 * sample_rate)

            for start_idx in range(0, num_samples, cycle_samples):
                end_idx = min(num_samples, start_idx + speech_samples)
                sub_t = t[start_idx:end_idx]
                speech_burst = (
                    0.08 * np.sin(2 * np.pi * 180 * sub_t)
                    + 0.05 * np.sin(2 * np.pi * 360 * sub_t)
                    + 0.03 * np.sin(2 * np.pi * 720 * sub_t)
                    + np.random.normal(0, 0.01, len(sub_t))
                )
                signal[start_idx:end_idx] += speech_burst.astype(np.float32)

            return np.clip(signal, -1.0, 1.0)
