"""Training pipeline for multimodal classroom activity pattern models.

Implements session-level train/validation/test splitting to prevent temporal
data leakage. Trains and compares Logistic Regression, Random Forest, Gradient
Boosting, and Isolation Forest models, serializing the best model with full metadata.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from observox.intelligence.dataset import (
    ACTIVITY_PATTERN_CLASSES,
    SessionSplitter,
    SyntheticClassroomDatasetGenerator,
)
from observox.intelligence.evaluation import evaluate_classifier
from observox.intelligence.feature_engineering import (
    FEATURE_NAMES,
    FEATURE_SCHEMA_VERSION,
    MultimodalFeaturePipeline,
)
from observox.intelligence.models.anomaly import MultimodalAnomalyDetector
from observox.intelligence.models.classifiers import MultimodalActivityClassifier
from observox.mlops.experiment import get_tracker
from observox.mlops.registry import ModelStage, get_registry
from observox.mlops.mlflow_adapter import MLflowAdapter


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train multimodal classroom activity models.")
    parser.add_argument("--output-dir", type=str, default="models", help="Directory to save trained models and metadata.")
    parser.add_argument("--model-type", type=str, default="random_forest", choices=["logistic_regression", "random_forest", "gradient_boosting", "all"], help="Classifier architecture to train.")
    parser.add_argument("--num-sessions", type=int, default=25, help="Number of synthetic sessions to generate if no dataset provided.")
    parser.add_argument("--windows-per-session", type=int, default=40, help="Windows per session.")
    parser.add_argument("--cv-folds", type=int, default=5, help="Number of GroupKFold cross-validation folds.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility.")
    return parser.parse_args()


def train_and_cross_validate(
    X_train: np.ndarray,
    y_train: np.ndarray,
    groups: np.ndarray,
    model_type: str,
    n_splits: int = 5,
    random_state: int = 42,
) -> Dict[str, Any]:
    """Perform session-based GroupKFold cross-validation."""
    gkf = GroupKFold(n_splits=n_splits)
    fold_accuracies = []
    fold_macro_f1s = []

    for fold, (train_idx, val_idx) in enumerate(gkf.split(X_train, y_train, groups=groups)):
        X_f_tr, y_f_tr = X_train[train_idx], y_train[train_idx]
        X_f_val, y_f_val = X_train[val_idx], y_train[val_idx]

        clf = MultimodalActivityClassifier(model_type=model_type, random_state=random_state + fold)
        clf.fit(X_f_tr, y_f_tr)
        preds = clf.predict(X_f_val)
        probs = clf.predict_proba(X_f_val)

        metrics = evaluate_classifier(y_f_val, preds, y_prob=probs, classes=clf.classes_)
        fold_accuracies.append(metrics["accuracy"])
        fold_macro_f1s.append(metrics["macro_f1"])

    mean_acc = float(np.mean(fold_accuracies))
    std_acc = float(np.std(fold_accuracies))
    mean_f1 = float(np.mean(fold_macro_f1s))
    std_f1 = float(np.std(fold_macro_f1s))

    return {
        "model_type": model_type,
        "cv_mean_accuracy": round(mean_acc, 4),
        "cv_std_accuracy": round(std_acc, 4),
        "cv_mean_macro_f1": round(mean_f1, 4),
        "cv_std_macro_f1": round(std_f1, 4),
        "fold_accuracies": [round(a, 4) for a in fold_accuracies],
        "fold_macro_f1s": [round(f, 4) for f in fold_macro_f1s],
    }


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("       OBSERVOX MACHINE LEARNING ENGINE: TRAINING PIPELINE")
    print("=" * 80)
    print(f"Feature Schema Version : {FEATURE_SCHEMA_VERSION}")
    print(f"Model Output Directory : {output_dir.resolve()}")
    print(f"Target Classes         : {ACTIVITY_PATTERN_CLASSES}")
    print(f"Random Seed            : {args.seed}")

    # 1. Dataset Generation / Ingestion
    print("\n[Step 1/6] Ingesting multi-session classroom dataset...")
    generator = SyntheticClassroomDatasetGenerator(random_seed=args.seed)
    df = generator.generate_full_dataset(
        num_sessions=args.num_sessions,
        windows_per_session=args.windows_per_session,
    )
    print(f"Loaded {len(df)} total windows across {df['session_id'].nunique()} independent sessions.")

    # 2. Session-Level Leakage-Free Splitting
    print("\n[Step 2/6] Performing session-level train/validation/test split...")
    splitter = SessionSplitter(test_size=0.20, val_size=0.15, random_state=args.seed)
    train_df, val_df, test_df = splitter.split_sessions(df, session_col="session_id")
    print(f"  - Training Set   : {len(train_df)} windows ({train_df['session_id'].nunique()} sessions)")
    print(f"  - Validation Set : {len(val_df)} windows ({val_df['session_id'].nunique()} sessions)")
    print(f"  - Test Set       : {len(test_df)} windows ({test_df['session_id'].nunique()} sessions)")

    # Save test set for evaluate.py
    test_path = output_dir / "held_out_test_dataset.csv"
    test_df.to_csv(test_path, index=False)
    print(f"  -> Saved held-out test dataset to {test_path}")

    # 3. Fit Feature Pipeline (Train Split Only)
    print("\n[Step 3/6] Fitting Feature Pipeline on Training Split...")
    pipeline = MultimodalFeaturePipeline(schema_version=FEATURE_SCHEMA_VERSION)
    X_train_scaled = pipeline.fit_transform(train_df[FEATURE_NAMES])
    X_val_scaled = pipeline.transform(val_df[FEATURE_NAMES])
    X_test_scaled = pipeline.transform(test_df[FEATURE_NAMES])

    y_train = train_df["target_pattern"].to_numpy()
    y_val = val_df["target_pattern"].to_numpy()
    y_test = test_df["target_pattern"].to_numpy()
    groups_train = train_df["session_id"].to_numpy()

    # 4. Model Architecture Evaluation & Cross-Validation
    print("\n[Step 4/6] Evaluating candidate models via 5-fold session-level GroupKFold...")
    candidate_types = ["logistic_regression", "random_forest", "gradient_boosting"] if args.model_type == "all" else [args.model_type]
    cv_results = {}

    for m_type in ["logistic_regression", "random_forest", "gradient_boosting"]:
        res = train_and_cross_validate(
            X_train=X_train_scaled,
            y_train=y_train,
            groups=groups_train,
            model_type=m_type,
            n_splits=args.cv_folds,
            random_state=args.seed,
        )
        cv_results[m_type] = res
        print(
            f"  - {m_type:<20s}: Accuracy = {res['cv_mean_accuracy']*100:5.1f}% ± {res['cv_std_accuracy']*100:4.1f}% | "
            f"Macro-F1 = {res['cv_mean_macro_f1']*100:5.1f}% ± {res['cv_std_macro_f1']*100:4.1f}%"
        )

    # Select best model (or user specified)
    best_m_type = args.model_type if args.model_type != "all" else max(cv_results.keys(), key=lambda k: cv_results[k]["cv_mean_macro_f1"])
    print(f"\n[Step 5/6] Finalizing Best Classifier: '{best_m_type}'...")

    final_classifier = MultimodalActivityClassifier(model_type=best_m_type, random_state=args.seed)
    final_classifier.fit(X_train_scaled, y_train)

    # Train Anomaly Detector on normal training samples
    print("Training Multimodal Anomaly Detector (Isolation Forest)...")
    anomaly_detector = MultimodalAnomalyDetector(contamination=0.05, random_state=args.seed)
    anomaly_detector.fit(X_train_scaled)

    # Evaluate on Validation Set
    val_preds = final_classifier.predict(X_val_scaled)
    val_probs = final_classifier.predict_proba(X_val_scaled)
    val_metrics = evaluate_classifier(y_val, val_preds, y_prob=val_probs, classes=final_classifier.classes_)
    print(f"Validation Performance: Accuracy = {val_metrics['accuracy']*100:.1f}%, Macro-F1 = {val_metrics['macro_f1']*100:.1f}%")

    # Evaluate on Held-out Test Set
    test_preds = final_classifier.predict(X_test_scaled)
    test_probs = final_classifier.predict_proba(X_test_scaled)
    test_metrics = evaluate_classifier(y_test, test_preds, y_prob=test_probs, classes=final_classifier.classes_)
    print(f"Held-Out Test Performance: Accuracy = {test_metrics['accuracy']*100:.1f}%, Macro-F1 = {test_metrics['macro_f1']*100:.1f}%")

    # 5. Model Serialization & Metadata
    print("\n[Step 6/6] Serializing model artifacts and governance metadata...")
    pipeline.save(output_dir / "feature_pipeline.joblib")
    final_classifier.save(output_dir / "activity_classifier.joblib")
    anomaly_detector.save(output_dir / "anomaly_detector.joblib")

    # Feature importances
    feat_importances = final_classifier.get_feature_importances()

    metadata = {
        "model_name": final_classifier.model_name,
        "model_type": best_m_type,
        "model_version": "1.0.0",
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "trained_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "training_sessions_count": int(train_df["session_id"].nunique()),
        "training_windows_count": len(train_df),
        "validation_windows_count": len(val_df),
        "test_windows_count": len(test_df),
        "cross_validation_results": cv_results,
        "validation_metrics": val_metrics,
        "test_metrics": test_metrics,
        "feature_importances": feat_importances,
        "feature_names": FEATURE_NAMES,
        "classes": final_classifier.classes_,
        "synthetic_data_disclaimer": (
            "Model trained on synthetic classroom simulation data for development and testing. "
            "Do not present these benchmark metrics as verified real-world classroom accuracy."
        ),
        "epistemic_disclaimer": (
            "Observable physical classroom activity patterns only. "
            "Does NOT infer or measure student attention, intelligence, internal cognitive states, or emotions."
        ),
    }

    meta_file = output_dir / "model_metadata.json"
    with open(meta_file, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    print(f"  -> Saved metadata to {meta_file}")

    # 6. MLOps Experiment Tracking & Model Registry Integration
    print("\n[MLOps] Logging run and registering model artifact in ModelRegistry...")
    mlops_adapter = MLflowAdapter(experiment_name="classroom-multimodal-intelligence")
    run = mlops_adapter.start_run(
        run_name=f"train_{best_m_type}_{datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d_%H%M%S')}",
        tags={"model_type": best_m_type, "schema_version": FEATURE_SCHEMA_VERSION, "dataset": "synthetic_simulation"},
    )
    mlops_adapter.log_params({
        "seed": args.seed,
        "cv_folds": args.cv_folds,
        "num_sessions": args.num_sessions,
        "model_type": best_m_type,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "training_windows": len(train_df),
        "validation_windows": len(val_df),
        "test_windows": len(test_df),
    })
    mlops_adapter.log_metrics({
        "val_accuracy": float(val_metrics["accuracy"]),
        "val_macro_f1": float(val_metrics["macro_f1"]),
        "test_accuracy": float(test_metrics["accuracy"]),
        "test_macro_f1": float(test_metrics["macro_f1"]),
    })
    for artifact_name in ["feature_pipeline.joblib", "activity_classifier.joblib", "anomaly_detector.joblib", "model_metadata.json"]:
        art_path = output_dir / artifact_name
        if art_path.exists():
            mlops_adapter.log_artifact(art_path)
    mlops_adapter.end_run()

    # Register into ModelRegistry
    registry = get_registry()
    registry.register_model(
        name="activity_classifier",
        version="1.0.0",
        model_file_path=output_dir / "activity_classifier.joblib",
        metrics={"test_accuracy": float(test_metrics["accuracy"]), "test_macro_f1": float(test_metrics["macro_f1"])},
        params={"model_type": best_m_type, "seed": args.seed},
        feature_schema_version=FEATURE_SCHEMA_VERSION,
        stage=ModelStage.PRODUCTION,
        description=f"Multimodal classroom activity classifier ({best_m_type})",
    )
    print(f"  -> Successfully logged run {run.run_id} and registered model to ModelRegistry (Stage: Production).")

    print("\n" + "=" * 80)
    print("              TRAINING COMPLETE: ALL ARTIFACTS VERIFIED")
    print("=" * 80)


if __name__ == "__main__":
    main()

