"""Unit tests for Phase 3 Intelligent Audio Processing Engine.

Tests audio preprocessing, resampling, clipping detection, noise floor estimation,
spectral centroid, spectral rolloff, MFCCs, acoustic variability, Voice Activity
Detection (VAD), discussion turn-taking, and recording quality diagnostics.
"""

from pathlib import Path
import numpy as np
import pytest

from observox.audio.discussion import DiscussionActivityAnalyzer
from observox.audio.features import (
    compute_acoustic_variability,
    compute_mfcc,
    compute_rms,
    compute_spectral_centroid,
    compute_spectral_rolloff,
    compute_zcr,
    extract_comprehensive_features,
)
from observox.audio.preprocessing import (
    convert_to_mono,
    detect_clipping,
    estimate_noise_floor,
    frame_audio,
    resample_audio,
    sanitize_audio,
    validate_audio_format,
)
from observox.audio.quality import AudioQualityAssessor
from observox.audio.vad import VoiceActivityDetector


def test_audio_format_validation(tmp_path: Path) -> None:
    """Verify audio format validation rules."""
    valid_wav = tmp_path / "test.wav"
    valid_wav.write_bytes(b"RIFF" + b"\x00" * 40)
    ok, msg = validate_audio_format(valid_wav)
    assert ok is True

    bad_ext = tmp_path / "test.exe"
    bad_ext.write_bytes(b"MZ" + b"\x00" * 40)
    ok_bad, _ = validate_audio_format(bad_ext)
    assert ok_bad is False

    empty_wav = tmp_path / "empty.wav"
    empty_wav.write_bytes(b"")
    ok_empty, _ = validate_audio_format(empty_wav)
    assert ok_empty is False

    # Numpy array validation
    arr = np.zeros(16000, dtype=np.float32)
    ok_arr, _ = validate_audio_format(arr)
    assert ok_arr is True


def test_audio_sanitization_and_resampling() -> None:
    """Verify NaN/Inf removal, DC bias centering, and polyphase resampling."""
    # Signal with NaNs, Infs, and DC bias
    dirty = np.array([0.2, 0.3, np.nan, 0.1, np.inf, 0.4], dtype=np.float32)
    clean = sanitize_audio(dirty)

    assert np.isfinite(clean).all()
    assert np.all(clean >= -1.0) and np.all(clean <= 1.0)

    # Pure DC offset signal without clipping
    dc_sig = np.array([0.2, 0.4, 0.3, 0.5, 0.1], dtype=np.float32)
    centered = sanitize_audio(dc_sig)
    assert float(np.mean(centered)) == pytest.approx(0.0, abs=1e-5)

    # Resample 1 second from 48000 Hz to 16000 Hz
    t = np.linspace(0, 1.0, 48000, endpoint=False)
    sig_48k = 0.5 * np.sin(2 * np.pi * 440 * t)
    sig_16k = resample_audio(sig_48k, orig_sr=48000, target_sr=16000)

    assert len(sig_16k) == 16000
    assert float(np.max(sig_16k)) == pytest.approx(0.5, abs=0.05)


def test_clipping_detection() -> None:
    """Verify digital saturation clipping is accurately flagged."""
    t = np.linspace(0, 1.0, 16000, endpoint=False)
    clean_sig = 0.4 * np.sin(2 * np.pi * 300 * t)
    is_clip, ratio, count = detect_clipping(clean_sig)
    assert is_clip is False
    assert count == 0

    # Amplified clipped signal
    clipped_sig = np.clip(1.8 * np.sin(2 * np.pi * 300 * t), -1.0, 1.0)
    is_clip_hard, ratio_hard, count_hard = detect_clipping(clipped_sig)
    assert is_clip_hard is True
    assert ratio_hard > 0.10
    assert count_hard > 1000


def test_noise_floor_estimation() -> None:
    """Verify 10th percentile energy accurately identifies stationary noise floor."""
    # 2 seconds: clean silence + low Gaussian noise floor (sigma=0.01)
    noise = np.random.normal(0, 0.01, 32000).astype(np.float32)
    floor = estimate_noise_floor(noise)
    assert floor == pytest.approx(0.01, abs=0.005)


def test_spectral_features() -> None:
    """Verify spectral centroid, spectral rolloff, MFCCs, and variability."""
    t = np.linspace(0, 1.0, 16000, endpoint=False)
    # 440 Hz tone
    sig_440 = 0.3 * np.sin(2 * np.pi * 440 * t)
    centroid_440 = compute_spectral_centroid(sig_440, sr=16000)
    # Centroid should center near 440 Hz
    assert 350.0 <= centroid_440 <= 550.0

    # 3000 Hz tone
    sig_3000 = 0.3 * np.sin(2 * np.pi * 3000 * t)
    centroid_3000 = compute_spectral_centroid(sig_3000, sr=16000)
    assert 2800.0 <= centroid_3000 <= 3200.0

    # Rolloff
    rolloff = compute_spectral_rolloff(sig_440, sr=16000, roll_percent=0.85)
    assert rolloff >= 400.0

    # MFCC extraction
    mean_mfcc, std_mfcc = compute_mfcc(sig_440, sr=16000, n_mfcc=13)
    assert len(mean_mfcc) == 13
    assert len(std_mfcc) == 13

    # Acoustic variability
    var_flat = compute_acoustic_variability(sig_440)
    # Steady tone has negligible variability
    assert var_flat == pytest.approx(0.0, abs=0.01)

    # Bursting signal has high variability
    bursting = np.copy(sig_440)
    bursting[8000:] = 0.0
    var_burst = compute_acoustic_variability(bursting)
    assert var_burst > var_flat


def test_voice_activity_detector() -> None:
    """Verify Voice Activity Detector identifies speech segments and rejects silence."""
    vad = VoiceActivityDetector(sample_rate=16000)
    t = np.linspace(0, 6.0, 6 * 16000, endpoint=False)
    sig = np.random.normal(0, 0.001, len(t)).astype(np.float32)

    # Insert speech burst between 1.5s and 4.0s (fundamental ~220Hz + harmonics)
    s_idx = int(1.5 * 16000)
    e_idx = int(4.0 * 16000)
    st = t[s_idx:e_idx]
    burst = (
        0.09 * np.sin(2 * np.pi * 220 * st)
        + 0.05 * np.sin(2 * np.pi * 440 * st)
        + 0.03 * np.sin(2 * np.pi * 880 * st)
    )
    sig[s_idx:e_idx] += burst.astype(np.float32)

    segments = vad.extract_speech_segments(sig)
    assert len(segments) >= 1
    # First segment should start around ~1.5s and end around ~4.0s
    assert segments[0].start_time == pytest.approx(1.5, abs=0.25)
    assert segments[0].end_time == pytest.approx(4.0, abs=0.35)
    assert segments[0].duration == pytest.approx(2.5, abs=0.40)
    assert segments[0].mean_confidence >= 0.50


def test_discussion_and_turn_taking() -> None:
    """Verify discussion analyzer identifies turn-taking opportunities between speech bursts."""
    analyzer = DiscussionActivityAnalyzer(sample_rate=16000)
    t = np.linspace(0, 10.0, 10 * 16000, endpoint=False)
    sig = np.random.normal(0, 0.001, len(t)).astype(np.float32)

    # Speaker 1: 1.0s to 3.0s
    t1 = t[16000:48000]
    sig[16000:48000] += (0.08 * np.sin(2 * np.pi * 200 * t1)).astype(np.float32)

    # Conversational Pause: 3.0s to 4.2s (1.2s pause)

    # Speaker 2: 4.2s to 7.0s
    t2 = t[int(4.2 * 16000) : int(7.0 * 16000)]
    sig[int(4.2 * 16000) : int(7.0 * 16000)] += (0.08 * np.sin(2 * np.pi * 320 * t2)).astype(np.float32)

    rep = analyzer.analyze_discussion(sig)
    assert rep.speech_segments_count == 2
    assert rep.turn_taking_opportunities == 1
    assert rep.speech_ratio > 35.0
    assert "discussion" in rep.acoustic_trend


def test_audio_quality_assessor() -> None:
    """Verify recording quality assessment, clipping warnings, and SNR calculation."""
    assessor = AudioQualityAssessor()

    # 1. Normal clean speech-like signal (speech burst + ambient pause)
    t = np.linspace(0, 3.0, 3 * 16000, endpoint=False)
    normal_audio = np.random.normal(0, 0.001, len(t)).astype(np.float32)
    # Speech burst for first 1.5s
    normal_audio[:24000] += (0.08 * np.sin(2 * np.pi * 260 * t[:24000])).astype(np.float32)
    rep_normal = assessor.assess_audio(normal_audio)
    assert rep_normal.quality_status == "optimal"
    assert rep_normal.is_acceptable is True
    assert rep_normal.is_clipping is False

    # 2. Hard clipped signal
    clipped_audio = np.clip(1.8 * np.sin(2 * np.pi * 260 * t), -1.0, 1.0)
    rep_clip = assessor.assess_audio(clipped_audio)
    assert rep_clip.quality_status == "clipping"
    assert rep_clip.is_acceptable is False
    assert len(rep_clip.warnings) >= 1

    # 3. Dead silent / muted signal
    dead_audio = np.zeros(16000, dtype=np.float32)
    rep_silent = assessor.assess_audio(dead_audio)
    assert rep_silent.quality_status == "silent"
    assert rep_silent.is_acceptable is False
