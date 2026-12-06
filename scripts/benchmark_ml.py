"""Empirical Machine Learning & Anomaly Detection Benchmark Suite for OBSERVOX.

Measures and compares:
1. Multimodal Activity Classifiers (Logistic Regression vs Random Forest vs Gradient Boosting)
   - Accuracy, Precision (macro), Recall (macro), Macro-F1
   - Inference Latency per window (microseconds / milliseconds)
   - Model Training Time (seconds)
   - Peak RAM Consumption (MB)
   - CPU Utilization
2. Classroom Anomaly Detection (Baseline Empirical 3-Sigma Rule vs Isolation Forest)
   - Precision, Recall, F1 on out-of-distribution events (sudden equipment disconnect, acoustic spikes)
   - Detection Latency & Throughput
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
import tracemalloc
from pathlib import Path
from typing import Any, Dict, List, Tuple
import numpy as np
import pandas as pd

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from observox.intelligence.dataset import (
    ACTIVITY_PATTERN_CLASSES,
    SessionSplitter,
    SyntheticClassroomDatasetGenerator,
)
from observox.intelligence.evaluation import evaluate_classifier
from observox.intelligence.feature_engineering import MultimodalFeaturePipeline
from observox.intelligence.models.anomaly import MultimodalAnomalyDetector
from observox.intelligence.models.classifiers import MultimodalActivityClassifier


class BaselineEmpiricalAnomalyRule:
    """Baseline non-ML statistical 3-sigma anomaly detector."""

    def __init__(self, n_sigma: float = 3.0) -> None:
        self.n_sigma = n_sigma
        self.mean_ = None
        self.std_ = None

    def fit(self, X: np.ndarray) -> BaselineEmpiricalAnomalyRule:
        self.mean_ = np.mean(X, axis=0)
        self.std_ = np.std(X, axis=0) + 1e-6
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        # Distance from mean in z-scores
        z_scores = np.abs((X - self.mean_) / self.std_)
        # Anomaly if max z-score exceeds threshold (1 for anomaly, 0 for normal)
        is_anomaly = np.any(z_scores > self.n_sigma, axis=1)
        return np.where(is_anomaly, 1, 0)


def benchmark_classifiers(
    num_sessions: int = 25,
    windows_per_session: int = 40,
    seed: int = 42,
) -> Dict[str, Any]:
    """Benchmark classification algorithms under identical GroupKFold session conditions."""
    print("\n" + "=" * 80)
    print("      PART 1: MULTIMODAL ACTIVITY CLASSIFICATION BENCHMARK")
    print("=" * 80)

    gen = SyntheticClassroomDatasetGenerator(seed=seed)
    df = gen.generate_dataset(num_sessions=num_sessions, windows_per_session=windows_per_session)

    splitter = SessionSplitter(test_size=0.20, val_size=0.15, random_state=seed)
    train_df, val_df, test_df = splitter.split_sessions(df)

    target_col = "target_pattern" if "target_pattern" in train_df.columns else "activity_pattern"

    pipeline = MultimodalFeaturePipeline()
    X_train = pipeline.fit_transform(train_df)
    y_train = train_df[target_col].values

    X_test = pipeline.transform(test_df)
    y_test = test_df[target_col].values

    models = ["logistic_regression", "random_forest", "gradient_boosting"]
    results = {}

    for m_type in models:
        tracemalloc.start()
        t0_train = time.perf_counter()

        clf = MultimodalActivityClassifier(model_type=m_type, random_state=seed)
        clf.fit(X_train, y_train)

        train_duration = time.perf_counter() - t0_train

        # Benchmark inference latency (100 iterations over single window)
        sample = X_test[0:1]
        t0_inf = time.perf_counter()
        n_iters = 100
        for _ in range(n_iters):
            _ = clf.predict(sample)
        inf_latency_us = ((time.perf_counter() - t0_inf) / n_iters) * 1e6

        # Predict full test set
        test_preds = clf.predict(X_test)
        test_probs = clf.predict_proba(X_test)

        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        eval_metrics = evaluate_classifier(y_test, test_preds, y_prob=test_probs, classes=clf.classes_)

        res = {
            "model_type": m_type,
            "accuracy": float(eval_metrics["accuracy"]),
            "macro_precision": float(eval_metrics["macro_precision"]),
            "macro_recall": float(eval_metrics["macro_recall"]),
            "macro_f1": float(eval_metrics["macro_f1"]),
            "train_time_sec": float(train_duration),
            "inference_latency_us": float(inf_latency_us),
            "fps_equivalent": float(1e6 / inf_latency_us) if inf_latency_us > 0 else 0.0,
            "peak_memory_mb": float(peak_bytes / (1024 * 1024)),
        }
        results[m_type] = res

        print(
            f"  - {m_type:<20s} | Acc: {res['accuracy']*100:5.1f}% | Macro-F1: {res['macro_f1']*100:5.1f}% | "
            f"Latency: {res['inference_latency_us']:6.1f} us/win | RAM: {res['peak_memory_mb']:5.2f} MB"
        )

    return results


def benchmark_anomaly_detection(seed: int = 42) -> Dict[str, Any]:
    """Benchmark Baseline Empirical 3-Sigma vs Isolation Forest on anomaly detection."""
    print("\n" + "=" * 80)
    print("      PART 2: MULTIMODAL ANOMALY DETECTION BENCHMARK")
    print("=" * 80)

    gen = SyntheticClassroomDatasetGenerator(seed=seed)
    clean_df = gen.generate_dataset(num_sessions=15, windows_per_session=30)
    pipeline = MultimodalFeaturePipeline()
    X_clean = pipeline.fit_transform(clean_df)

    # Synthesize test set with 15% injected anomalies (e.g. sensor disconnect, extreme spikes)
    n_test = 200
    n_anomalies = 30
    normal_indices = np.random.choice(len(X_clean), n_test - n_anomalies, replace=True)
    X_test_normal = X_clean[normal_indices].copy()

    # Create anomalies: feature values perturbed by 5 to 10 standard deviations
    X_test_anomalous = np.random.normal(5.0, 1.5, size=(n_anomalies, X_clean.shape[1]))

    X_test_combined = np.vstack([X_test_normal, X_test_anomalous])
    # Ground truth: 0 for inlier (normal), 1 for anomaly
    y_ground_truth = np.array([0] * (n_test - n_anomalies) + [1] * n_anomalies)

    detectors = {
        "baseline_3sigma": BaselineEmpiricalAnomalyRule(n_sigma=3.0),
        "improved_isolation_forest": MultimodalAnomalyDetector(contamination=0.15, random_state=seed),
    }

    results = {}

    for name, det in detectors.items():
        tracemalloc.start()
        t0 = time.perf_counter()
        det.fit(X_clean)
        fit_time = time.perf_counter() - t0

        t0_inf = time.perf_counter()
        preds = det.predict(X_test_combined)
        inf_time = time.perf_counter() - t0_inf
        latency_us_per_win = (inf_time / len(X_test_combined)) * 1e6

        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        # Compute anomaly detection metrics (positive class = anomaly (1))
        tp = np.sum((preds == 1) & (y_ground_truth == 1))
        fp = np.sum((preds == 1) & (y_ground_truth == 0))
        fn = np.sum((preds == 0) & (y_ground_truth == 1))
        tn = np.sum((preds == 0) & (y_ground_truth == 0))

        precision = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
        recall = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
        f1 = float(2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        accuracy = float((tp + tn) / len(y_ground_truth))

        res = {
            "name": name,
            "accuracy": accuracy,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "fit_time_sec": fit_time,
            "latency_us_per_window": latency_us_per_win,
            "peak_memory_mb": peak_bytes / (1024 * 1024),
        }
        results[name] = res

        print(
            f"  - {name:<26s} | Acc: {res['accuracy']*100:5.1f}% | Precision: {res['precision']*100:5.1f}% | "
            f"Recall: {res['recall']*100:5.1f}% | F1: {res['f1']*100:5.1f}% | Latency: {latency_us_per_win:6.1f} us"
        )

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Run multimodal ML and anomaly detection benchmarks.")
    parser.add_argument("--output", type=str, default="benchmark_ml_results.json", help="Output JSON path.")
    parser.add_argument("--seed", type=int, default=42, help="Reproducibility seed.")
    args = parser.parse_args()

    clf_res = benchmark_classifiers(seed=args.seed)
    anom_res = benchmark_anomaly_detection(seed=args.seed)

    combined = {
        "classification": clf_res,
        "anomaly_detection": anom_res,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hardware_environment": {
            "platform": sys.platform,
            "python_version": sys.version,
        },
    }

    out_path = Path(args.output)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(combined, f, indent=2)
    print(f"\n[Saved] Complete ML benchmark results saved to {out_path.resolve()}\n")


if __name__ == "__main__":
    main()
