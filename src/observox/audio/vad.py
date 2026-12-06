"""Voice Activity Detection (VAD) and speech/non-speech classification engine.

Combines sub-band speech energy (300-3400 Hz), dynamic noise floor tracking,
spectral centroid dynamics, and hangover smoothing. Operates 100% locally
without third-party neural runtimes or speech-to-text decoding.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple
import numpy as np

from observox.audio.features import compute_rms, compute_spectral_centroid, compute_zcr
from observox.audio.preprocessing import estimate_noise_floor, frame_audio, sanitize_audio


@dataclass
class SpeechSegment:
    """Detected contiguous speech activity interval."""

    start_time: float
    end_time: float
    duration: float
    mean_confidence: float

    def to_dict(self) -> dict:
        """Convert segment to dictionary."""
        return {
            "start_time": round(self.start_time, 2),
            "end_time": round(self.end_time, 2),
            "duration": round(self.duration, 2),
            "mean_confidence": round(self.mean_confidence, 3),
        }


def is_active_speech(
    samples: np.ndarray,
    rms_threshold: float = 0.015,
    zcr_threshold: float = 0.04,
) -> bool:
    """Determine whether acoustic energy and frequency variation indicate active speech.

    Args:
        samples: 1D mono audio samples.
        rms_threshold: Minimum RMS energy.
        zcr_threshold: Minimum Zero-Crossing Rate.

    Returns:
        bool: True if both RMS and ZCR exceed speech activity thresholds.
    """
    if samples is None or len(samples) == 0:
        return False
    rms = compute_rms(samples)
    zcr = compute_zcr(samples)
    return bool(rms >= rms_threshold and zcr >= zcr_threshold)


def is_silence_interval(
    samples: np.ndarray,
    silence_threshold: float = 0.005,
) -> bool:
    """Determine whether an audio segment falls below the ambient silence floor.

    Args:
        samples: 1D mono audio samples.
        silence_threshold: Upper RMS bound for room silence.

    Returns:
        bool: True if segment is silent.
    """
    if samples is None or len(samples) == 0:
        return True
    rms = compute_rms(samples)
    return bool(rms <= silence_threshold)


class VoiceActivityDetector:
    """Multi-feature Voice Activity Detector with adaptive noise tracking and hangover smoothing."""

    def __init__(
        self,
        sample_rate: int = 16000,
        frame_duration_ms: float = 30.0,
        hop_duration_ms: float = 15.0,
        energy_threshold_factor: float = 2.2,
        min_speech_duration_ms: float = 150.0,
        min_silence_duration_ms: float = 250.0,
        speech_band_low_hz: float = 300.0,
        speech_band_high_hz: float = 3400.0,
    ) -> None:
        """Initialize the Voice Activity Detector.

        Args:
            sample_rate: Audio sampling rate in Hz.
            frame_duration_ms: Frame analysis duration in milliseconds.
            hop_duration_ms: Hop step duration in milliseconds.
            energy_threshold_factor: Multiplier above noise floor required for speech confidence.
            min_speech_duration_ms: Minimum duration to filter short acoustic glitches.
            min_silence_duration_ms: Maximum intra-speech pause bridged by hangover logic.
            speech_band_low_hz: Lower bound of primary human vocal tract frequencies.
            speech_band_high_hz: Upper bound of primary human vocal tract frequencies.
        """
        self.sample_rate = sample_rate
        self.frame_len = int((frame_duration_ms / 1000.0) * sample_rate)
        self.hop_len = int((hop_duration_ms / 1000.0) * sample_rate)
        self.energy_factor = energy_threshold_factor
        self.min_speech_frames = int((min_speech_duration_ms / 1000.0) * sample_rate / self.hop_len)
        self.hangover_frames = int((min_silence_duration_ms / 1000.0) * sample_rate / self.hop_len)
        self.speech_band = (speech_band_low_hz, speech_band_high_hz)

    def compute_speech_band_energy_ratio(self, frame: np.ndarray) -> float:
        """Compute the ratio of spectral energy concentrated in human speech frequencies (300-3400 Hz)."""
        fft_vals = np.abs(np.fft.rfft(frame)) ** 2
        total_energy = float(np.sum(fft_vals))
        if total_energy <= 1e-9:
            return 0.0

        freqs = np.fft.rfftfreq(len(frame), d=1.0 / self.sample_rate)
        band_mask = (freqs >= self.speech_band[0]) & (freqs <= self.speech_band[1])
        band_energy = float(np.sum(fft_vals[band_mask]))
        return float(band_energy / total_energy)

    def detect_speech_frames(
        self,
        audio: np.ndarray,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Compute frame-level speech activity decision and continuous confidence.

        Args:
            audio: 1D audio sample array.

        Returns:
            Tuple[np.ndarray, np.ndarray]: (binary_speech_flags, continuous_confidence_scores)
        """
        clean_audio = sanitize_audio(audio)
        if len(clean_audio) < self.frame_len:
            return np.zeros(0, dtype=bool), np.zeros(0, dtype=np.float32)

        frames = frame_audio(clean_audio, frame_length=self.frame_len, hop_length=self.hop_len)
        num_frames = len(frames)
        if num_frames == 0:
            return np.zeros(0, dtype=bool), np.zeros(0, dtype=np.float32)

        # 1. Estimate ambient noise floor
        noise_floor = estimate_noise_floor(clean_audio, frame_length=self.frame_len, hop_length=self.hop_len)
        energy_threshold = max(0.005, noise_floor * self.energy_factor)

        confidences = np.zeros(num_frames, dtype=np.float32)
        raw_speech = np.zeros(num_frames, dtype=bool)

        for i in range(num_frames):
            frame = frames[i]
            rms = compute_rms(frame)
            zcr = compute_zcr(frame)
            band_ratio = self.compute_speech_band_energy_ratio(frame)

            # Energy score: how far above noise floor
            energy_score = min(1.0, max(0.0, (rms - noise_floor) / max(1e-4, energy_threshold)))

            # Speech band score (speech has > 45% energy in 300-3400 Hz)
            band_score = min(1.0, max(0.0, (band_ratio - 0.25) / 0.50))

            # ZCR score: speech ZCR resides in 0.03 to 0.45 range
            zcr_score = 1.0 if (0.02 <= zcr <= 0.45) else 0.2

            # Unified frame confidence
            conf = 0.50 * energy_score + 0.35 * band_score + 0.15 * zcr_score
            confidences[i] = conf
            if conf >= 0.50 and rms >= energy_threshold:
                raw_speech[i] = True

        # 2. Apply hangover smoothing (bridges short intra-phrase dropouts)
        smoothed = np.copy(raw_speech)
        silence_count = 0
        in_speech = False

        for i in range(num_frames):
            if raw_speech[i]:
                in_speech = True
                silence_count = 0
                smoothed[i] = True
            elif in_speech:
                silence_count += 1
                if silence_count <= self.hangover_frames:
                    smoothed[i] = True
                    confidences[i] = max(confidences[i], 0.55)
                else:
                    in_speech = False

        return smoothed, confidences

    def extract_speech_segments(
        self,
        audio: np.ndarray,
        start_offset: float = 0.0,
    ) -> List[SpeechSegment]:
        """Extract contiguous speech segments with start, end, and duration timestamps.

        Args:
            audio: 1D audio sample array.
            start_offset: Initial time offset in seconds.

        Returns:
            List[SpeechSegment]: Extracted speech segments.
        """
        flags, confidences = self.detect_speech_frames(audio)
        if len(flags) == 0:
            return []

        segments: List[SpeechSegment] = []
        hop_sec = self.hop_len / self.sample_rate

        in_seg = False
        seg_start_idx = 0

        for i, is_speech in enumerate(flags):
            if is_speech and not in_seg:
                in_seg = True
                seg_start_idx = i
            elif not is_speech and in_seg:
                in_seg = False
                seg_len_frames = i - seg_start_idx
                if seg_len_frames >= self.min_speech_frames:
                    start_t = start_offset + (seg_start_idx * hop_sec)
                    end_t = start_offset + (i * hop_sec)
                    dur = end_t - start_t
                    mean_conf = float(np.mean(confidences[seg_start_idx:i]))
                    segments.append(
                        SpeechSegment(
                            start_time=start_t,
                            end_time=end_t,
                            duration=dur,
                            mean_confidence=mean_conf,
                        )
                    )

        # Handle segment running up to the end
        if in_seg:
            seg_len_frames = len(flags) - seg_start_idx
            if seg_len_frames >= self.min_speech_frames:
                start_t = start_offset + (seg_start_idx * hop_sec)
                end_t = start_offset + (len(flags) * hop_sec)
                dur = end_t - start_t
                mean_conf = float(np.mean(confidences[seg_start_idx:]))
                segments.append(
                    SpeechSegment(
                        start_time=start_t,
                        end_time=end_t,
                        duration=dur,
                        mean_confidence=mean_conf,
                    )
                )

        return segments
