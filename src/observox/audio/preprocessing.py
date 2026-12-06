"""Audio signal preprocessing, validation, normalization, and clipping detection module."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple, Union
import numpy as np
from scipy import signal as scipy_signal

from observox.config.logging_config import get_logger

logger = get_logger("observox.audio.preprocessing")

SUPPORTED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".wma", ".webm"}


def convert_to_mono(audio: np.ndarray) -> np.ndarray:
    """Ensure audio signal is single-channel (mono) float32 array.

    Args:
        audio: 1D or 2D numpy audio array.

    Returns:
        np.ndarray: 1D float32 mono audio array.
    """
    if audio is None or len(audio) == 0:
        return np.array([], dtype=np.float32)

    if audio.ndim == 1:
        return audio.astype(np.float32)

    # 2D stereo/multichannel: determine channel axis
    if audio.shape[0] <= 8 and audio.shape[0] < audio.shape[1]:
        mono = np.mean(audio, axis=0)
    else:
        mono = np.mean(audio, axis=1)

    return mono.astype(np.float32)


def sanitize_audio(audio: np.ndarray) -> np.ndarray:
    """Sanitize audio array: replace NaNs/Infs, remove DC bias, and clamp to [-1.0, 1.0].

    Args:
        audio: Input numpy array.

    Returns:
        np.ndarray: Sanitized 1D float32 array.
    """
    if audio is None or len(audio) == 0:
        return np.array([], dtype=np.float32)

    mono = convert_to_mono(audio)

    # Replace NaNs and Infs with 0.0
    if not np.isfinite(mono).all():
        mono = np.nan_to_num(mono, nan=0.0, posinf=1.0, neginf=-1.0)

    # Remove DC bias (center signal around zero)
    mean_val = float(np.mean(mono))
    if abs(mean_val) > 1e-5:
        mono = mono - mean_val

    # Clamp to [-1.0, 1.0]
    return np.clip(mono, -1.0, 1.0).astype(np.float32)


def resample_audio(
    audio: np.ndarray,
    orig_sr: int,
    target_sr: int = 16000,
) -> np.ndarray:
    """Resample audio signal to standard target sample rate (default: 16,000 Hz).

    Uses polyphase rational filtering from scipy.signal for high audio fidelity.

    Args:
        audio: Input 1D audio array.
        orig_sr: Source sample rate in Hz.
        target_sr: Target sample rate in Hz.

    Returns:
        np.ndarray: Resampled 1D float32 array at target_sr.
    """
    if audio is None or len(audio) == 0 or orig_sr == target_sr:
        return sanitize_audio(audio) if audio is not None else np.array([], dtype=np.float32)

    gcd = math_gcd(orig_sr, target_sr)
    up = target_sr // gcd
    down = orig_sr // gcd

    resampled = scipy_signal.resample_poly(audio, up, down)
    return sanitize_audio(resampled)


def math_gcd(a: int, b: int) -> int:
    """Helper to compute Greatest Common Divisor."""
    import math
    return math.gcd(a, b)


def validate_audio_format(path_or_data: Union[str, Path, np.ndarray]) -> Tuple[bool, str]:
    """Validate whether an input file or numpy array conforms to supported audio standards.

    Args:
        path_or_data: File path or numpy audio array.

    Returns:
        Tuple[bool, str]: (is_valid, message)
    """
    if isinstance(path_or_data, (str, Path)):
        p = Path(path_or_data)
        if not p.exists():
            return False, f"Audio file does not exist: {p}"
        ext = p.suffix.lower()
        if ext not in SUPPORTED_AUDIO_EXTENSIONS:
            return False, f"Unsupported audio format '{ext}'. Supported formats: {sorted(SUPPORTED_AUDIO_EXTENSIONS)}"
        if p.stat().st_size == 0:
            return False, f"Audio file is empty (0 bytes): {p}"
        return True, "Valid audio file format"

    elif isinstance(path_or_data, np.ndarray):
        if path_or_data.size == 0:
            return False, "Audio sample array is empty (0 samples)"
        if path_or_data.ndim > 2:
            return False, f"Invalid audio dimensions: {path_or_data.ndim}D array (expected 1D or 2D)"
        return True, "Valid audio numpy array"

    return False, f"Invalid audio input type: {type(path_or_data).__name__}"


def detect_clipping(
    audio: np.ndarray,
    clipping_threshold: float = 0.99,
    ratio_warning_threshold: float = 0.001,
) -> Tuple[bool, float, int]:
    """Detect digital saturation / clipping in the audio signal.

    Clipping occurs when microphone gain is set too high, truncating waveform peaks.

    Args:
        audio: 1D audio sample array.
        clipping_threshold: Absolute sample amplitude threshold indicating clipping.
        ratio_warning_threshold: Fraction of clipped samples above which clipping is flagged.

    Returns:
        Tuple[bool, float, int]: (is_clipping, clipping_ratio, clipped_samples_count)
    """
    if audio is None or len(audio) == 0:
        return False, 0.0, 0

    clipped_count = int(np.count_nonzero(np.abs(audio) >= clipping_threshold))
    total_samples = len(audio)
    clipping_ratio = float(clipped_count / total_samples)
    is_clipping = bool(clipping_ratio >= ratio_warning_threshold)

    return is_clipping, round(clipping_ratio, 6), clipped_count


def estimate_noise_floor(
    audio: np.ndarray,
    frame_length: int = 512,
    hop_length: int = 256,
    percentile: float = 10.0,
) -> float:
    """Estimate the ambient acoustic noise floor using short-time frame energy percentiles.

    In classroom recordings, the 10th percentile of short-time frame RMS energies
    corresponds to stationary background noise (HVAC, projector fan, quiet room floor).

    Args:
        audio: 1D audio sample array.
        frame_length: Frame length in samples (~32ms at 16kHz).
        hop_length: Hop length between frames (~16ms at 16kHz).
        percentile: Energy percentile representing noise floor.

    Returns:
        float: Estimated ambient noise floor RMS.
    """
    if audio is None or len(audio) < frame_length:
        return 0.0

    frames = frame_audio(audio, frame_length=frame_length, hop_length=hop_length)
    if len(frames) == 0:
        return 0.0

    frame_rms = np.sqrt(np.mean(np.square(frames), axis=1))
    noise_floor = float(np.percentile(frame_rms, percentile))
    return float(max(1e-6, noise_floor))


def frame_audio(
    audio: np.ndarray,
    frame_length: int = 512,
    hop_length: int = 256,
) -> np.ndarray:
    """Slice a 1D audio signal into overlapping 2D frames.

    Args:
        audio: 1D audio array.
        frame_length: Number of samples per frame.
        hop_length: Advance step between consecutive frames.

    Returns:
        np.ndarray: 2D array of shape (num_frames, frame_length).
    """
    if audio is None or len(audio) < frame_length:
        return np.zeros((0, frame_length), dtype=np.float32)

    num_frames = 1 + (len(audio) - frame_length) // hop_length
    shape = (num_frames, frame_length)
    strides = (audio.strides[0] * hop_length, audio.strides[0])
    return np.lib.stride_tricks.as_strided(audio, shape=shape, strides=strides)
