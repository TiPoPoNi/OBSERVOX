"""Comprehensive model evaluation and calibration reporting script."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict
import numpy as np
import pandas as pd

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from observox.intelligence.dataset import (
    ACTIVITY_PATTERN_CLASSES,
    SyntheticClassroomDatasetGenerator,
)
from observox.intelligence.evaluation import (
    analyze_classification_errors,
    evaluate_anomaly_detector,
    evaluate_classifier,
)
from observox.intelligence.feature_engineering import (
    FEATURE_NAMES,
    MultimodalFeaturePipeline,
)
from observox.intelligence.models.anomaly import MultimodalAnomalyDetector
from observox.intelligence.models.classifiers import MultimodalActivityClassifier


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate multimodal activity pattern models.")
    parser.add_argument("--model-dir", type=str, default="models", help="Directory containing trained model artifacts.")
    parser.add_argument("--test-data", type=str, default=None, help="Path to held-out test dataset CSV.")
    parser.add_argument("--report-output", type=str, default="evaluation_report.json", help="Path to save evaluation report JSON.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    model_dir = Path(args.model_dir)

    print("=" * 82)
    print("      OBSERVOX MACHINE LEARNING ENGINE: COMPREHENSIVE EVALUATION")
    print("=" * 82)

    # 1. Load Model Bundle
    print(f"\n[1/4] Loading model artifacts from {model_dir.resolve()}...")
    pipeline = MultimodalFeaturePipeline.load(model_dir / "feature_pipeline.joblib")
    classifier = MultimodalActivityClassifier.load(model_dir / "activity_classifier.joblib")
    anomaly_detector = MultimodalAnomalyDetector.load(model_dir / "anomaly_detector.joblib")

    meta_file = model_dir / "model_metadata.json"
    metadata = {}
    if meta_file.exists():
        with open(meta_file, "r", encoding="utf-8") as f:
            metadata = json.load(f)

    print(f"Loaded {classifier.model_name} (v{classifier.model_version}) trained at {metadata.get('trained_at', 'unknown')}")

    # 2. Ingest Test Data
    print("\n[2/4] Loading test dataset...")
    test_path = Path(args.test_data) if args.test_data else (model_dir / "held_out_test_dataset.csv")

    if test_path.exists():
        test_df = pd.read_csv(test_path)
        print(f"Loaded held-out test dataset from {test_path} ({len(test_df)} windows across {test_df['session_id'].nunique()} sessions).")
    else:
        print("Held-out test CSV not found. Generating fresh synthetic test sessions...")
        gen = SyntheticClassroomDatasetGenerator(random_seed=999)
        test_df = gen.generate_full_dataset(num_sessions=6, windows_per_session=40)

    # 3. Transform Features & Run Predictions
    print("\n[3/4] Transforming features and evaluating predictions...")
    X_test_scaled = pipeline.transform(test_df[FEATURE_NAMES])
    y_test = test_df["target_pattern"].to_numpy()

    y_pred = classifier.predict(X_test_scaled)
    y_prob = classifier.predict_proba(X_test_scaled)

    # Anomaly evaluation
    has_anomaly_labels = "is_anomaly" in test_df.columns
    anomaly_metrics = {}
    if has_anomaly_labels:
        y_anom_true = test_df["is_anomaly"].to_numpy(dtype=int)
        y_anom_pred = anomaly_detector.predict(X_test_scaled)
        anomaly_metrics = evaluate_anomaly_detector(y_anom_true, y_anom_pred)

    # Primary Multiclass Evaluation
    eval_results = evaluate_classifier(y_test, y_pred, y_prob=y_prob, classes=classifier.classes_)
    errors = analyze_classification_errors(y_test, y_pred)

    # 4. Print Structured Performance Report
    print("\n" + "=" * 82)
    print("                         SUMMARY PERFORMANCE METRICS")
    print("=" * 82)
    print(f"Accuracy                 : {eval_results['accuracy']*100:5.2f}%")
    print(f"Macro Precision          : {eval_results['macro_precision']*100:5.2f}%")
    print(f"Macro Recall             : {eval_results['macro_recall']*100:5.2f}%")
    print(f"Macro F1-Score           : {eval_results['macro_f1']*100:5.2f}%")
    print(f"Weighted F1-Score        : {eval_results['weighted_f1']*100:5.2f}%")
    if eval_results.get("roc_auc_ovr") is not None:
        print(f"Multi-Class ROC-AUC (OvR): {eval_results['roc_auc_ovr']:.4f}")
    if eval_results.get("brier_score") is not None:
        print(f"Multi-Class Brier Score  : {eval_results['brier_score']:.4f} (lower is better)")
    if eval_results.get("expected_calibration_error") is not None:
        print(f"Expected Calibration ECE : {eval_results['expected_calibration_error']:.4f}")

    print("\n" + "-" * 82)
    print("                         PER-CLASS CLASSIFICATION REPORT")
    print("-" * 82)
    print(f"{'Class Name':<28} | {'Precision':<10} | {'Recall':<10} | {'F1-Score':<10} | {'Support':<8}")
    print("-" * 82)
    for c_name, m in eval_results["per_class"].items():
        print(f"{c_name:<28} | {m['precision']*100:8.1f}%  | {m['recall']*100:8.1f}%  | {m['f1']*100:8.1f}%  | {m['support']:<8}")
    print("-" * 82)

    # Confusion Matrix
    print("\n" + "-" * 82)
    print("                         NORMALIZED CONFUSION MATRIX")
    print("-" * 82)
    short_classes = [c[:12] for c in classifier.classes_]
    label_corner = "True \\ Pred"
    header = f"{label_corner:<14} | " + " | ".join([f"{sc:>10}" for sc in short_classes])
    print(header)
    print("-" * len(header))
    for i, row in enumerate(eval_results["confusion_matrix_normalized"]):
        row_str = " | ".join([f"{val*100:9.1f}%" for val in row])
        print(f"{short_classes[i]:<14} | {row_str}")
    print("-" * len(header))

    # Error Analysis
    if errors:
        print("\n" + "-" * 82)
        print("                     TOP MISCLASSIFICATION ERROR PAIRS")
        print("-" * 82)
        for err in errors:
            print(
                f"  - Ground Truth: '{err['ground_truth']}' -> Predicted: '{err['predicted']}' "
                f"({err['count']} errors, {err['percentage_of_errors']}% of total misclassifications)"
            )

    # Anomaly Detection Report
    if anomaly_metrics:
        print("\n" + "-" * 82)
        print("                     ANOMALY DETECTION REPORT (ISOLATION FOREST)")
        print("-" * 82)
        print(f"Accuracy         : {anomaly_metrics['accuracy']*100:5.1f}%")
        print(f"Precision        : {anomaly_metrics['precision']*100:5.1f}%")
        print(f"Recall           : {anomaly_metrics['recall']*100:5.1f}%")
        print(f"F1-Score         : {anomaly_metrics['f1']*100:5.1f}%")
        print(f"Detection Rate   : {anomaly_metrics['detection_rate']*100:5.1f}%")

    # Save complete evaluation output
    full_report = {
        "model_metadata": metadata,
        "evaluation_metrics": eval_results,
        "error_analysis": errors,
        "anomaly_metrics": anomaly_metrics,
        "feature_importances": classifier.get_feature_importances(),
    }
    report_path = Path(args.report_output)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(full_report, f, indent=2)
    print(f"\nSaved comprehensive evaluation report to {report_path.resolve()}")
    print("=" * 82)


if __name__ == "__main__":
    main()
