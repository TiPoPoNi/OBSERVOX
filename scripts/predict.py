"""Real-time multimodal inference CLI script for classroom observation windows."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from observox.core.schemas.fusion import SynchronizedWindow
from observox.intelligence.inference import MLInferenceEngine


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run multimodal pattern inference on classroom observation windows.")
    parser.add_argument("--model-dir", type=str, default="models", help="Directory containing trained model bundle.")
    parser.add_argument("--force-baseline", action="store_true", help="Force deterministic baseline heuristic mode.")
    parser.add_argument("--visual-presence", type=float, default=0.88, help="Visual presence ratio [0.0, 1.0].")
    parser.add_argument("--movement-level", type=float, default=0.35, help="Participant movement level [0.0, 1.0].")
    parser.add_argument("--audio-activity", type=float, default=0.75, help="Audio activity ratio [0.0, 1.0].")
    parser.add_argument("--rms-energy", type=float, default=0.045, help="RMS acoustic energy.")
    parser.add_argument("--face-count", type=float, default=18.0, help="Detected face count.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    model_dir = None if args.force_baseline else Path(args.model_dir)
    engine = MLInferenceEngine(model_dir=model_dir)

    print("=" * 76)
    print("      OBSERVOX MULTIMODAL ACTIVITY PATTERN INFERENCE")
    print("=" * 76)
    print(f"Inference Mode : {engine.inference_mode.upper()}")
    if engine.classifier:
        print(f"Loaded Model   : {engine.classifier.model_name} (v{engine.classifier.model_version})")

    # Construct input window
    window = SynchronizedWindow(
        window_index=1,
        window_start=0.0,
        window_end=5.0,
        has_visual_data=args.visual_presence > 0.0,
        face_count=args.face_count,
        visual_presence_ratio=args.visual_presence,
        movement_distance=args.movement_level * 40.0,
        movement_level=args.movement_level,
        mean_detection_confidence=0.92,
        frame_count=75,
        has_audio_data=True,
        rms_energy=args.rms_energy,
        zero_crossing_rate=0.06,
        audio_activity_ratio=args.audio_activity,
        silence_ratio=1.0 - args.audio_activity,
        noise_level="low",
        visual_quality_score=0.95,
        audio_snr_db=22.0,
        audio_clipping_ratio=0.0,
        vad_speech_confidence=0.96,
    )

    print("\nInput Observation Window:")
    print(f"  - Visual Presence Ratio : {window.visual_presence_ratio:.2f}")
    print(f"  - Participant Movement   : {window.movement_level:.2f}")
    print(f"  - Audio Activity Ratio  : {window.audio_activity_ratio:.2f}")
    print(f"  - RMS Acoustic Energy   : {window.rms_energy:.4f}")

    result = engine.predict_window(window)

    print("\nInference Output:")
    print(f"  - Predicted Pattern : {result.predicted_pattern}")
    print(f"  - Confidence Score  : {result.confidence*100:.1f}%")
    print(f"  - Anomaly Status    : {'ANOMALOUS' if result.is_anomaly else 'NORMAL'} (Score: {result.anomaly_score:.2f})")
    print("\nClass Probability Distribution:")
    for cls_name, prob in sorted(result.probabilities.items(), key=lambda x: x[1], reverse=True):
        bar = "#" * int(prob * 30)
        print(f"    {cls_name:<25s}: {prob*100:5.1f}% | {bar}")

    print("\nExplanation:")
    print(f"  {result.explanation}")
    print("\nEpistemic Notice:")
    print(f"  {result.epistemic_disclaimer}")
    print("=" * 76)


if __name__ == "__main__":
    main()

