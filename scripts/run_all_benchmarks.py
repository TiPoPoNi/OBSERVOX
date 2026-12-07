"""Unified Master Benchmark Suite for OBSERVOX.

Executes and aggregates empirical measurements across all perceptual, fusion,
and machine learning subsystems without hardcoded placeholder metrics:
1. Detection & Tracking: ``scripts.benchmark_vision``
2. Voice Activity Detection & Acoustic Features: ``scripts.benchmark_audio``
3. Multimodal Synchronization & Fusion: ``scripts.benchmark_fusion``
4. Supervised Activity Classification & Anomaly Detection: ``scripts.benchmark_ml``
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import platform
import sys
import time
from pathlib import Path
from typing import Any, Dict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.benchmark_audio import run_audio_benchmark
from scripts.benchmark_fusion import run_benchmark as run_fusion_benchmark
from scripts.benchmark_ml import benchmark_anomaly_detection, benchmark_classifiers
from scripts.benchmark_vision import run_benchmark as run_vision_benchmark


def main() -> None:
    parser = argparse.ArgumentParser(description="Run complete unified benchmark suite for OBSERVOX.")
    parser.add_argument(
        "--output-json",
        type=str,
        default="benchmark_master_results.json",
        help="Path to save aggregated genuinely measured benchmark results.",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducible ML evaluation.")
    parser.add_argument("--num-sessions", type=int, default=25, help="Synthetic session count for ML split evaluation.")
    parser.add_argument("--windows-per-session", type=int, default=40, help="Windows per session for ML split evaluation.")
    args = parser.parse_args()

    start_time = time.perf_counter()

    print("=" * 82)
    print("        OBSERVOX COMPLETE SUBSYSTEM BENCHMARK & EVALUATION SUITE")
    print("=" * 82)
    print(f"Platform : {platform.platform()}")
    print(f"Processor: {platform.processor()} ({os.cpu_count()} logical cores)")
    print(f"Python   : {platform.python_version()}")
    print(f"Time     : {datetime.datetime.now(datetime.timezone.utc).isoformat()}")

    vision_results = run_vision_benchmark()
    audio_results = run_audio_benchmark()
    fusion_results = run_fusion_benchmark()
    ml_clf_results = benchmark_classifiers(
        num_sessions=args.num_sessions,
        windows_per_session=args.windows_per_session,
        seed=args.seed,
    )
    ml_anom_results = benchmark_anomaly_detection(seed=args.seed)

    elapsed_sec = round(time.perf_counter() - start_time, 2)

    master_benchmarks: Dict[str, Any] = {
        "metadata": {
            "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "platform": platform.platform(),
            "processor": platform.processor(),
            "logical_cores": os.cpu_count(),
            "python_version": platform.python_version(),
            "seed": args.seed,
            "ml_sample_config": {
                "num_sessions": args.num_sessions,
                "windows_per_session": args.windows_per_session,
            },
            "execution_duration_sec": elapsed_sec,
            "data_origin": "Genuine in-process execution on synthetic deterministic fixtures",
        },
        "components": {
            "vision_and_tracking": vision_results,
            "voice_activity_and_audio_features": audio_results,
            "multimodal_fusion": fusion_results,
            "activity_classification": ml_clf_results,
            "anomaly_detection": ml_anom_results,
        },
    }

    out_json = Path(args.output_json)
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(master_benchmarks, f, indent=2)
    print(f"\n[Saved] Measured benchmark suite results saved to {out_json.resolve()}")
    print(f"Total benchmark duration: {elapsed_sec}s")


if __name__ == "__main__":
    main()
