"""Empirical Audio Engine and VAD Benchmark Suite for OBSERVOX.

Measures:
1. Voice Activity Detection (VAD) Precision, Recall, and F1-score across acoustic scenarios:
   - Clean speech baseline
   - Moderate classroom ambient noise (10 dB SNR)
   - High ambient HVAC/projector noise (5 dB SNR)
   - Pure classroom quiet/silence
   - Interactive turn-taking discussion
2. Feature extraction throughput and latency (audio seconds processed per second of compute).
3. Real-Time Factor (RTF) and memory utilization.
"""

from __future__ import annotations

import sys
import time
import tracemalloc
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from observox.audio.discussion import DiscussionActivityAnalyzer
from observox.audio.features import extract_comprehensive_features
from observox.audio.quality import AudioQualityAssessor
from observox.audio.vad import VoiceActivityDetector


def generate_labeled_speech_scenario(
    scenario_type: str,
    duration_seconds: float = 20.0,
    sample_rate: int = 16000,
) -> Tuple[np.ndarray, np.ndarray]:
    """Generate synthetic audio with frame-level ground truth speech activity labels.

    Returns:
        Tuple[np.ndarray, np.ndarray]: (audio_samples, ground_truth_speech_flags_per_frame)
    """
    num_samples = int(duration_seconds * sample_rate)
    t = np.linspace(0.0, duration_seconds, num_samples, endpoint=False)
    audio = np.zeros(num_samples, dtype=np.float32)

    # Frame timing for 30ms frames with 15ms hop
    hop_samples = int(0.015 * sample_rate)
    frame_samples = int(0.030 * sample_rate)
    num_frames = 1 + (num_samples - frame_samples) // hop_samples
    ground_truth = np.zeros(num_frames, dtype=bool)

    # Determine speech burst intervals (in seconds)
    speech_intervals: List[Tuple[float, float]] = []

    if scenario_type == "clean_speech":
        # Two clean speech bursts: 2.0s to 8.0s, and 12.0s to 17.0s
        speech_intervals = [(2.0, 8.0), (12.0, 17.0)]
        noise_sigma = 0.001

    elif scenario_type == "moderate_noise_snr10":
        speech_intervals = [(2.0, 7.0), (10.0, 16.0)]
        noise_sigma = 0.015  # ~10-12 dB SNR

    elif scenario_type == "high_noise_snr5":
        speech_intervals = [(3.0, 8.0), (11.0, 16.0)]
        noise_sigma = 0.035  # ~5 dB SNR

    elif scenario_type == "pure_silence":
        speech_intervals = []
        noise_sigma = 0.0008

    elif scenario_type == "interactive_discussion":
        # Alternating speakers with short pauses
        speech_intervals = [(1.0, 4.0), (5.2, 8.5), (10.0, 13.5), (14.8, 18.0)]
        noise_sigma = 0.002

    else:
        speech_intervals = [(2.0, 10.0)]
        noise_sigma = 0.002

    # Add background noise floor
    audio += np.random.normal(0, noise_sigma, num_samples).astype(np.float32)

    # Add speech acoustic content
    for start_t, end_t in speech_intervals:
        s_idx = int(start_t * sample_rate)
        e_idx = int(end_t * sample_rate)
        sub_t = t[s_idx:e_idx]

        # Multi-harmonic vocal tract simulation (F0=180Hz, F1=360Hz, F2=720Hz, F3=1440Hz)
        vocal_sig = (
            0.08 * np.sin(2 * np.pi * 180 * sub_t)
            + 0.05 * np.sin(2 * np.pi * 360 * sub_t)
            + 0.03 * np.sin(2 * np.pi * 720 * sub_t)
            + 0.02 * np.sin(2 * np.pi * 1440 * sub_t)
            + np.random.normal(0, 0.005, len(sub_t))
        )
        audio[s_idx:e_idx] += vocal_sig.astype(np.float32)

        # Mark ground truth frames
        for f_idx in range(num_frames):
            frame_t = f_idx * 0.015
            if start_t <= frame_t <= end_t:
                ground_truth[f_idx] = True

    return np.clip(audio, -1.0, 1.0), ground_truth


def evaluate_vad_metrics(
    predictions: np.ndarray,
    ground_truth: np.ndarray,
) -> Dict[str, float]:
    """Calculate Precision, Recall, and F1 Score for frame-level VAD predictions."""
    min_len = min(len(predictions), len(ground_truth))
    preds = predictions[:min_len]
    gt = ground_truth[:min_len]

    tp = int(np.count_nonzero(preds & gt))
    fp = int(np.count_nonzero(preds & ~gt))
    fn = int(np.count_nonzero(~preds & gt))
    tn = int(np.count_nonzero(~preds & ~gt))

    precision = float(tp / (tp + fp)) if (tp + fp) > 0 else (1.0 if fn == 0 else 0.0)
    recall = float(tp / (tp + fn)) if (tp + fn) > 0 else 1.0
    f1 = float(2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    accuracy = float((tp + tn) / min_len) if min_len > 0 else 1.0

    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "accuracy": round(accuracy, 4),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
    }


def run_audio_benchmark() -> Dict[str, Any]:
    """Execute complete empirical audio processing benchmark suite."""
    vad = VoiceActivityDetector(sample_rate=16000)
    quality_assessor = AudioQualityAssessor()
    discussion_analyzer = DiscussionActivityAnalyzer(sample_rate=16000)

    scenarios = [
        ("Clean Lecture Speech (15+ dB SNR)", "clean_speech"),
        ("Moderate Ambient Noise (10 dB SNR)", "moderate_noise_snr10"),
        ("Challenging HVAC Noise (5 dB SNR)", "high_noise_snr5"),
        ("Pure Classroom Quiet / Silence", "pure_silence"),
        ("Interactive Turn-Taking Discussion", "interactive_discussion"),
    ]

    results: Dict[str, Any] = {}

    print("=" * 96)
    print("  OBSERVOX INTELLIGENT AUDIO ENGINE & VAD BENCHMARK REPORT")
    print("  Evaluating Multi-Feature Spectral VAD, Discussion Analysis, and Quality Diagnostics")
    print("=" * 96)
    print(f"{'Acoustic Scenario':<38} | {'Precision':<9} | {'Recall':<7} | {'F1-Score':<8} | {'Latency':<8} | {'RTF':<8}")
    print("-" * 96)

    for label, sc_key in scenarios:
        audio, gt = generate_labeled_speech_scenario(sc_key, duration_seconds=20.0, sample_rate=16000)

        tracemalloc.start()
        start_t = time.perf_counter()

        # Run VAD speech frame detection
        pred_flags, confs = vad.detect_speech_frames(audio)

        # Run Discussion & Quality Diagnostics
        quality_rep = quality_assessor.assess_audio(audio)
        disc_rep = discussion_analyzer.analyze_discussion(audio)

        compute_dur = time.perf_counter() - start_t
        _, peak_mem = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        vad_scores = evaluate_vad_metrics(pred_flags, gt)

        # Latency per 1 second of audio
        audio_dur = 20.0
        rtf = compute_dur / audio_dur if audio_dur > 0 else 0.0  # Real-Time Factor (< 1.0 is faster than real-time)
        throughput_audio_sec = audio_dur / compute_dur if compute_dur > 0 else 0.0
        lat_ms = (compute_dur / len(pred_flags)) * 1000.0 if len(pred_flags) > 0 else 0.0

        results[sc_key] = {
            "label": label,
            "metrics": vad_scores,
            "rtf": round(rtf, 4),
            "throughput_audio_sec_per_sec": round(throughput_audio_sec, 1),
            "peak_mem_kb": round(peak_mem / 1024.0, 1),
            "quality_status": quality_rep.quality_status,
            "turn_taking_opportunities": disc_rep.turn_taking_opportunities,
        }

        f1_str = f"{vad_scores['f1'] * 100:.1f}%"
        prec_str = f"{vad_scores['precision'] * 100:.1f}%"
        rec_str = f"{vad_scores['recall'] * 100:.1f}%"

        print(f"{label:<38} | {prec_str:<9} | {rec_str:<7} | {f1_str:<8} | {lat_ms:<6.3f}ms | {rtf:<6.4f}x")

    print("-" * 96)

    # Feature Extraction Latency Benchmark
    print("\n" + "=" * 96)
    print("  ACOUSTIC FEATURE EXTRACTION BENCHMARK (100 windows of 5.0 seconds)")
    print("=" * 96)

    sample_win = np.random.normal(0, 0.02, 5 * 16000).astype(np.float32)
    start_t = time.perf_counter()
    for _ in range(100):
        extract_comprehensive_features(sample_win, sr=16000)
    feat_dur = time.perf_counter() - start_t
    feat_lat_ms = (feat_dur / 100.0) * 1000.0
    feat_fps = 100.0 / feat_dur

    print(f"Comprehensive Feature Extraction Latency: {feat_lat_ms:.2f} ms per 5.0s window")
    print(f"Feature Extraction Processing Speed      : {feat_fps:.1f} windows / second ({(feat_fps * 5.0):.1f}x real-time)")
    print("=" * 96 + "\n")

    results["_feature_extraction"] = {
        "latency_per_5s_window_ms": round(feat_lat_ms, 2),
        "windows_per_sec": round(feat_fps, 1),
        "realtime_factor_x": round(feat_fps * 5.0, 1),
    }

    return results


if __name__ == "__main__":
    run_audio_benchmark()

