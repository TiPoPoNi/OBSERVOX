"""Unit tests for Multimodal Machine Learning Subsystem (Phase 5).

Validates:
1. Feature extraction consistency and schema adherence (FEATURE_SCHEMA_VERSION).
2. Feature pipeline imputation, scaling, serialization, and deserialization.
3. Strict session-level train/validation/test splitting with zero data leakage.
4. Classifier architectures (Logistic Regression, Random Forest, Gradient Boosting).
5. Unsupervised anomaly detection with Isolation Forest.
6. MLInferenceEngine runtime execution and graceful baseline heuristic fallback.
7. Comprehensive evaluation metrics, calibration (ECE, Brier), and error analysis.
8. Epistemological safeguard verification across all model artifacts.
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from observox.core.schemas.fusion import SynchronizedWindow
from observox.intelligence.dataset import (
    ACTIVITY_PATTERN_CLASSES,
    SessionSplitter,
    SyntheticClassroomDatasetGenerator,
)
from observox.intelligence.evaluation import (
    analyze_classification_errors,
    compute_confidence_intervals,
    evaluate_anomaly_detector,
    evaluate_classifier,
)
from observox.intelligence.feature_engineering import (
    FEATURE_NAMES,
    FEATURE_SCHEMA_VERSION,
    MultimodalFeatureExtractor,
    MultimodalFeaturePipeline,
)
from observox.intelligence.inference import MLInferenceEngine, PatternInferenceResult
from observox.intelligence.models.anomaly import MultimodalAnomalyDetector
from observox.intelligence.models.classifiers import MultimodalActivityClassifier


@pytest.fixture
def sample_window() -> SynchronizedWindow:
    """Provide a representative synchronized observation window."""
    return SynchronizedWindow(
        window_index=1,
        window_start=0.0,
        window_end=5.0,
        has_visual_data=True,
        face_count=18.0,
        visual_presence_ratio=0.88,
        movement_distance=14.0,
        movement_level=0.35,
        mean_detection_confidence=0.92,
        frame_count=75,
        has_audio_data=True,
        rms_energy=0.045,
        zero_crossing_rate=0.06,
        audio_activity_ratio=0.75,
        silence_ratio=0.25,
        noise_level="low",
        track_continuity=0.95,
        visual_quality_score=0.94,
        audio_snr_db=22.0,
        audio_clipping_ratio=0.0,
        vad_speech_confidence=0.96,
    )


def test_feature_extractor_schema_consistency(sample_window: SynchronizedWindow) -> None:
    """Verify that feature extractor outputs all 22 versioned feature names with finite values."""
    extractor = MultimodalFeatureExtractor()
    feat_dict = extractor.extract_from_window(sample_window)

    assert len(feat_dict) == len(FEATURE_NAMES)
    for name in FEATURE_NAMES:
        assert name in feat_dict
        val = feat_dict[name]
        assert isinstance(val, (int, float))
        assert not np.isnan(val)
        assert not np.isinf(val)


def test_feature_pipeline_fit_transform_and_persistence(tmp_path: Path) -> None:
    """Verify pipeline fits on training data, transforms cleanly, and saves/loads via joblib."""
    extractor = MultimodalFeatureExtractor()
    gen = SyntheticClassroomDatasetGenerator(random_seed=42)
    session = gen.generate_session("sess_01", num_windows=10)
    raw_wins = [w for w, _, _ in session]
    df = extractor.extract_from_session_sequence(raw_wins)

    pipeline = MultimodalFeaturePipeline(schema_version=FEATURE_SCHEMA_VERSION)
    X_scaled = pipeline.fit_transform(df)

    assert X_scaled.shape == (10, len(FEATURE_NAMES))
    # Standard scaled features should have approximately zero mean
    assert pytest.approx(float(np.mean(X_scaled)), abs=1e-1) == 0.0

    # Save and reload
    pipe_path = tmp_path / "test_pipeline.joblib"
    pipeline.save(pipe_path)
    loaded_pipe = MultimodalFeaturePipeline.load(pipe_path)

    X_loaded = loaded_pipe.transform(df)
    np.testing.assert_allclose(X_scaled, X_loaded, atol=1e-5)


def test_session_level_splitting_no_leakage() -> None:
    """Verify SessionSplitter strictly prevents adjacent window leakage between train, val, and test."""
    gen = SyntheticClassroomDatasetGenerator(random_seed=123)
    df = gen.generate_full_dataset(num_sessions=10, windows_per_session=20)

    splitter = SessionSplitter(test_size=0.20, val_size=0.20, random_state=42)
    train_df, val_df, test_df = splitter.split_sessions(df, session_col="session_id")

    train_sessions = set(train_df["session_id"])
    val_sessions = set(val_df["session_id"])
    test_sessions = set(test_df["session_id"])

    # Strict disjointness assertions
    assert train_sessions.isdisjoint(val_sessions)
    assert train_sessions.isdisjoint(test_sessions)
    assert val_sessions.isdisjoint(test_sessions)
    assert len(train_df) + len(val_df) + len(test_df) == len(df)


@pytest.mark.parametrize("m_type", ["logistic_regression", "random_forest", "gradient_boosting"])
def test_multimodal_classifiers_fit_and_predict(m_type: str) -> None:
    """Verify all supported classifier architectures fit, predict labels, and predict probabilities."""
    X_synthetic = np.random.randn(50, len(FEATURE_NAMES)).astype(np.float32)
    y_synthetic = np.random.choice(ACTIVITY_PATTERN_CLASSES, size=50)

    clf = MultimodalActivityClassifier(model_type=m_type, random_state=42)
    clf.fit(X_synthetic, y_synthetic)

    assert clf.is_fitted_ is True
    assert len(clf.classes_) > 0

    preds = clf.predict(X_synthetic[:5])
    probs = clf.predict_proba(X_synthetic[:5])

    assert len(preds) == 5
    assert probs.shape == (5, len(clf.classes_))
    # Probabilities must sum to 1.0
    for p_row in probs:
        assert pytest.approx(float(np.sum(p_row)), abs=1e-4) == 1.0

    # Feature importances must exist
    importances = clf.get_feature_importances()
    assert len(importances) == len(FEATURE_NAMES)


def test_multimodal_anomaly_detector_isolation_forest() -> None:
    """Verify Isolation Forest anomaly detector predicts binary indicator and bounded score."""
    X_synthetic = np.random.randn(60, len(FEATURE_NAMES)).astype(np.float32)
    detector = MultimodalAnomalyDetector(contamination=0.10, random_state=42)
    detector.fit(X_synthetic)

    assert detector.is_fitted_ is True
    preds = detector.predict(X_synthetic[:10])
    scores = detector.score_samples(X_synthetic[:10])

    assert len(preds) == 10
    assert set(preds).issubset({0, 1})
    assert len(scores) == 10
    assert np.all((scores >= 0.0) & (scores <= 1.0))


def test_inference_engine_ml_mode_and_graceful_fallback(tmp_path: Path, sample_window: SynchronizedWindow) -> None:
    """Verify MLInferenceEngine executes in ML mode when artifacts exist, and falls back gracefully when absent."""
    # 1. Fallback Mode (No model directory exists)
    fallback_engine = MLInferenceEngine(model_dir=tmp_path / "non_existent_dir")
    assert fallback_engine.inference_mode == "baseline_rule_heuristic"

    res_fallback = fallback_engine.predict_window(sample_window)
    assert isinstance(res_fallback, PatternInferenceResult)
    assert res_fallback.inference_mode == "baseline_rule_heuristic"
    assert res_fallback.predicted_pattern in ACTIVITY_PATTERN_CLASSES
    assert 0.0 <= res_fallback.confidence <= 1.0

    # 2. ML Mode (Train and save artifacts)
    gen = SyntheticClassroomDatasetGenerator(random_seed=42)
    df = gen.generate_full_dataset(num_sessions=5, windows_per_session=15)

    pipeline = MultimodalFeaturePipeline()
    X_scaled = pipeline.fit_transform(df[FEATURE_NAMES])
    clf = MultimodalActivityClassifier(model_type="random_forest", random_state=42)
    clf.fit(X_scaled, df["target_pattern"])

    anom = MultimodalAnomalyDetector(random_state=42)
    anom.fit(X_scaled)

    # Save artifacts into tmp_path
    pipeline.save(tmp_path / "feature_pipeline.joblib")
    clf.save(tmp_path / "activity_classifier.joblib")
    anom.save(tmp_path / "anomaly_detector.joblib")

    ml_engine = MLInferenceEngine(model_dir=tmp_path)
    assert ml_engine.inference_mode == "ml_model"

    res_ml = ml_engine.predict_window(sample_window)
    assert res_ml.inference_mode == "ml_model"
    assert res_ml.model_version == "1.0.0"
    assert res_ml.predicted_pattern in ACTIVITY_PATTERN_CLASSES
    assert 0.0 <= res_ml.confidence <= 1.0
    assert 0.0 <= res_ml.anomaly_score <= 1.0


def test_classifier_evaluation_metrics_and_calibration() -> None:
    """Verify evaluate_classifier computes accuracy, macro-F1, confusion matrix, ROC-AUC, and ECE."""
    y_true = ["lecture_presentation", "interactive_discussion", "quiet_study_or_work", "lecture_presentation"]
    y_pred = ["lecture_presentation", "interactive_discussion", "lecture_presentation", "lecture_presentation"]
    classes = ["interactive_discussion", "lecture_presentation", "quiet_study_or_work"]

    # Synthetic probabilities (4 samples x 3 classes)
    y_prob = np.array([
        [0.1, 0.8, 0.1],
        [0.8, 0.1, 0.1],
        [0.1, 0.7, 0.2],
        [0.2, 0.7, 0.1],
    ], dtype=float)

    metrics = evaluate_classifier(y_true, y_pred, y_prob=y_prob, classes=classes)

    assert metrics["accuracy"] == 0.75  # 3 of 4 correct
    assert "macro_f1" in metrics
    assert "confusion_matrix" in metrics
    assert "roc_auc_ovr" in metrics
    assert "brier_score" in metrics
    assert "expected_calibration_error" in metrics
    assert metrics["brier_score"] is not None
    assert metrics["expected_calibration_error"] is not None


def test_classification_error_analysis() -> None:
    """Verify error analysis correctly identifies and ranks top misclassification pairs."""
    y_true = ["lecture_presentation", "quiet_study_or_work", "quiet_study_or_work"]
    y_pred = ["break_or_transition", "lecture_presentation", "lecture_presentation"]

    errors = analyze_classification_errors(y_true, y_pred, top_n=2)
    assert len(errors) == 2
    # Top error should be quiet_study_or_work -> lecture_presentation (2 counts)
    assert errors[0]["ground_truth"] == "quiet_study_or_work"
    assert errors[0]["predicted"] == "lecture_presentation"
    assert errors[0]["count"] == 2


def test_epistemic_disclaimer_presence_across_components(sample_window: SynchronizedWindow) -> None:
    """Verify non-negotiable ethical disclaimer is attached to inference results and metadata."""
    engine = MLInferenceEngine()
    result = engine.predict_window(sample_window)

    assert "Observable physical classroom activity patterns only" in result.epistemic_disclaimer
    assert "Does NOT infer or measure student attention" in result.epistemic_disclaimer

    clf = MultimodalActivityClassifier(model_type="logistic_regression")
    meta = clf.get_metadata()
    assert "epistemic_disclaimer" in meta
    assert "attention" in meta["epistemic_disclaimer"]

