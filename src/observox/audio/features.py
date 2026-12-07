"""Acoustic feature extraction: RMS energy, ZCR, Spectral Centroid, Spectral Rolloff, MFCCs, and Acoustic Variability."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple
import librosa
import numpy as np

from observox.core.schemas.audio import NoiseLevel


def compute_rms(signal: np.ndarray) -> float:
    """Calculate Root Mean Square (RMS) energy of an audio segment.

    Args:
        signal: 1D audio sample array.

    Returns:
        float: RMS energy (0.0 to 1.0).
    """
    if signal is None or len(signal) == 0:
        return 0.0
    mean_sq = float(np.mean(np.square(signal)))
    return float(math.sqrt(max(0.0, mean_sq)))


def compute_zcr(signal: np.ndarray) -> float:
    """Calculate normalized Zero-Crossing Rate (ZCR) of an audio segment.

    Args:
        signal: 1D audio sample array.

    Returns:
        float: Fraction of zero-crossings (0.0 to 1.0).
    """
    if signal is None or len(signal) < 2:
        return 0.0
    zero_crossings = np.nonzero(np.diff(signal > 0))[0]
    return float(len(zero_crossings) / (len(signal) - 1))


def compute_spectral_centroid(signal: np.ndarray, sr: int = 16000) -> float:
    """Calculate the mean Spectral Centroid (frequency center of mass) in Hz.

    Higher spectral centroids indicate sibilant sounds or high-frequency hiss,
    while fundamental speech resides in the 500 Hz - 2500 Hz range.

    Args:
        signal: 1D audio sample array.
        sr: Sample rate in Hz.

    Returns:
        float: Mean spectral centroid in Hz.
    """
    if signal is None or len(signal) < 256:
        return 0.0
    try:
        sc = librosa.feature.spectral_centroid(y=signal, sr=sr, n_fft=min(1024, len(signal)))
        return float(np.mean(sc))
    except Exception:
        # Fallback pure FFT implementation
        fft_vals = np.abs(np.fft.rfft(signal))
        freqs = np.fft.rfftfreq(len(signal), d=1.0 / sr)
        sum_fft = np.sum(fft_vals)
        if sum_fft <= 1e-8:
            return 0.0
        return float(np.sum(freqs * fft_vals) / sum_fft)


def compute_spectral_rolloff(signal: np.ndarray, sr: int = 16000, roll_percent: float = 0.85) -> float:
    """Calculate the Spectral Rolloff frequency in Hz below which roll_percent of spectral energy lies.

    Args:
        signal: 1D audio sample array.
        sr: Sample rate in Hz.
        roll_percent: Energy cumulative percentile threshold (default: 0.85).

    Returns:
        float: Spectral rolloff frequency in Hz.
    """
    if signal is None or len(signal) < 256:
        return 0.0
    try:
        ro = librosa.feature.spectral_rolloff(y=signal, sr=sr, roll_percent=roll_percent, n_fft=min(1024, len(signal)))
        return float(np.mean(ro))
    except Exception:
        fft_vals = np.abs(np.fft.rfft(signal)) ** 2
        total_energy = np.sum(fft_vals)
        if total_energy <= 1e-8:
            return 0.0
        cum_energy = np.cumsum(fft_vals)
        cutoff_idx = int(np.searchsorted(cum_energy, roll_percent * total_energy))
        freqs = np.fft.rfftfreq(len(signal), d=1.0 / sr)
        return float(freqs[min(cutoff_idx, len(freqs) - 1)])


def compute_mfcc(
    signal: np.ndarray,
    sr: int = 16000,
    n_mfcc: int = 13,
) -> Tuple[List[float], List[float]]:
    """Extract Mel-Frequency Cepstral Coefficients (MFCCs).

    Captures the broad spectral envelope of speech vs. non-speech acoustics
    without linguistic speech-to-text decoding.

    Args:
        signal: 1D audio sample array.
        sr: Sample rate in Hz.
        n_mfcc: Number of MFCC coefficients to compute (standard: 13).

    Returns:
        Tuple[List[float], List[float]]: (mean_mfccs, std_mfccs)
    """
    if signal is None or len(signal) < 512:
        return [0.0] * n_mfcc, [0.0] * n_mfcc

    try:
        mfccs = librosa.feature.mfcc(y=signal, sr=sr, n_mfcc=n_mfcc, n_fft=min(1024, len(signal)))
        mean_mfcc = [float(val) for val in np.mean(mfccs, axis=1)]
        std_mfcc = [float(val) for val in np.std(mfccs, axis=1)]
        return mean_mfcc, std_mfcc
    except Exception:
        return [0.0] * n_mfcc, [0.0] * n_mfcc


def compute_acoustic_variability(
    signal: np.ndarray,
    frame_length: int = 512,
    hop_length: int = 256,
) -> float:
    """Calculate temporal acoustic energy variability (standard deviation of frame RMS).

    Active discussions produce dynamic bursts with high variability, whereas
    steady HVAC, computer fans, or room hum exhibit near-zero variability.

    Args:
        signal: 1D audio array.
        frame_length: Length of short-time frame in samples.
        hop_length: Hop step between frames.

    Returns:
        float: Standard deviation of short-time RMS energy.
    """
    if signal is None or len(signal) < frame_length:
        return 0.0

    num_frames = 1 + (len(signal) - frame_length) // hop_length
    if num_frames < 2:
        return 0.0

    frames = [
        signal[i * hop_length : i * hop_length + frame_length]
        for i in range(num_frames)
    ]
    frame_rms = [compute_rms(f) for f in frames]
    return float(np.std(frame_rms))


def classify_noise_level(
    rms: float,
    high_noise_threshold: float = 0.12,
    moderate_noise_threshold: float = 0.015,
) -> str:
    """Classify acoustic noise amplitude into low, moderate, or high.

    Args:
        rms: Window RMS energy.
        high_noise_threshold: Threshold above which noise is marked high.
        moderate_noise_threshold: Threshold above which noise is marked moderate.

    Returns:
        str: "low", "moderate", or "high".
    """
    if rms >= high_noise_threshold:
        return NoiseLevel.HIGH.value
    if rms >= moderate_noise_threshold:
        return NoiseLevel.MODERATE.value
    return NoiseLevel.LOW.value


def extract_comprehensive_features(
    signal: np.ndarray,
    sr: int = 16000,
) -> Dict[str, Any]:
    """Extract full acoustic feature profile for a given audio segment.

    Args:
        signal: 1D audio sample array.
        sr: Sample rate in Hz.

    Returns:
        Dict[str, Any]: Dictionary containing RMS, ZCR, spectral centroid,
                        spectral rolloff, acoustic variability, and noise level.
    """
    rms = compute_rms(signal)
    zcr = compute_zcr(signal)
    centroid = compute_spectral_centroid(signal, sr=sr)
    rolloff = compute_spectral_rolloff(signal, sr=sr)
    variability = compute_acoustic_variability(signal)
    noise_level = classify_noise_level(rms)

    return {
        "rms_energy": round(rms, 5),
        "zero_crossing_rate": round(zcr, 4),
        "spectral_centroid_hz": round(centroid, 1),
        "spectral_rolloff_hz": round(rolloff, 1),
        "acoustic_variability": round(variability, 5),
        "noise_level": noise_level,
    }
