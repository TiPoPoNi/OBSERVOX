"""Multimodal activity pattern inference engine with automatic baseline fallback.

Provides reliable runtime inference for classroom observation windows. When no trained
model artifacts are present, automatically falls back to an explicitly identified
deterministic baseline mode without application downtime.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Union, cast
import numpy as np
import pandas as pd

from observox.config.logging_config import get_logger
from observox.core.schemas.fusion import SynchronizedWindow
from observox.intelligence.dataset import ACTIVITY_PATTERN_CLASSES
from observox.intelligence.feature_engineering import (
    FEATURE_NAMES,
    MultimodalFeatureExtractor,
    MultimodalFeaturePipeline,
)
from observox.intelligence.models.anomaly import MultimodalAnomalyDetector
from observox.intelligence.models.classifiers import MultimodalActivityClassifier

logger = get_logger("observox.intelligence.inference")


@dataclass
class PatternInferenceResult:
    """Structured inference result for an individual observation window."""

    window_index: int
    window_start: float
    window_end: float
    predicted_pattern: str
    confidence: float
    probabilities: Dict[str, float]
    is_anomaly: bool
    anomaly_score: float
    inference_mode: str  # "ml_model" or "baseline_rule_heuristic"
    model_version: Optional[str] = None
    explanation: str = ""
    epistemic_disclaimer: str = (
        "Observable physical classroom activity patterns only. "
        "Does NOT infer or measure student attention, intelligence, internal cognitive states, or emotions."
    )

    def to_dict(self) -> Dict[str, Any]:
        """Convert inference result to dictionary."""
        return {
            "window_index": self.window_index,
            "window_start": round(self.window_start, 2),
            "window_end": round(self.window_end, 2),
            "predicted_pattern": self.predicted_pattern,
            "confidence": round(self.confidence, 3),
            "probabilities": {k: round(v, 4) for k, v in self.probabilities.items()},
            "is_anomaly": self.is_anomaly,
            "anomaly_score": round(self.anomaly_score, 3),
            "inference_mode": self.inference_mode,
            "model_version": self.model_version,
            "explanation": self.explanation,
            "epistemic_disclaimer": self.epistemic_disclaimer,
        }


class MLInferenceEngine:
    """Coordinates runtime feature extraction, model inference, and fallback."""

    def __init__(self, model_dir: Optional[Union[str, Path]] = None) -> None:
        self.model_dir = Path(model_dir) if model_dir else None
        self.extractor = MultimodalFeatureExtractor()

        self.feature_pipeline: Optional[MultimodalFeaturePipeline] = None
        self.classifier: Optional[MultimodalActivityClassifier] = None
        self.anomaly_detector: Optional[MultimodalAnomalyDetector] = None
        self.metadata: Dict[str, Any] = {}

        self.inference_mode: str = "baseline_rule_heuristic"
        self._load_models_if_available()

    def _load_models_if_available(self) -> None:
        """Attempt to load trained artifacts from disk; fallback to heuristic mode on failure."""
        if self.model_dir is None or not self.model_dir.exists():
            logger.info("No model directory provided or found. Operating in 'baseline_rule_heuristic' mode.")
            self.inference_mode = "baseline_rule_heuristic"
            return

        pipeline_path = self.model_dir / "feature_pipeline.joblib"
        classifier_path = self.model_dir / "activity_classifier.joblib"
        anomaly_path = self.model_dir / "anomaly_detector.joblib"
        meta_path = self.model_dir / "model_metadata.json"

        try:
            if pipeline_path.exists() and classifier_path.exists():
                self.feature_pipeline = MultimodalFeaturePipeline.load(pipeline_path)
                self.classifier = cast(
                    MultimodalActivityClassifier,
                    MultimodalActivityClassifier.load(classifier_path),
                )
                if anomaly_path.exists():
                    self.anomaly_detector = cast(
                        MultimodalAnomalyDetector,
                        MultimodalAnomalyDetector.load(anomaly_path),
                    )
                if meta_path.exists():
                    with open(meta_path, "r", encoding="utf-8") as f:
                        self.metadata = json.load(f)

                self.inference_mode = "ml_model"
                logger.info(
                    "Successfully loaded ML models from %s (Classifier: %s, v%s)",
                    self.model_dir, self.classifier.model_name, self.classifier.model_version
                )
            else:
                logger.info("Model artifacts missing in %s. Using baseline_rule_heuristic mode.", self.model_dir)
                self.inference_mode = "baseline_rule_heuristic"
        except Exception as exc:
            logger.warning("Error loading model artifacts: %s. Falling back to baseline_rule_heuristic mode.", exc)
            self.inference_mode = "baseline_rule_heuristic"

    def predict_window(
        self,
        window: SynchronizedWindow,
        prev_window: Optional[SynchronizedWindow] = None,
        history: Optional[List[SynchronizedWindow]] = None,
    ) -> PatternInferenceResult:
        """Predict activity pattern and anomaly indicators for a single synchronized window.

        Args:
            window: Target SynchronizedWindow.
            prev_window: Preceding window for temporal deltas.
            history: Recent window history.

        Returns:
            PatternInferenceResult: Complete inference result.
        """
        # If ML models are active, run statistical inference
        if self.inference_mode == "ml_model" and self.feature_pipeline and self.classifier:
            try:
                feat_dict = self.extractor.extract_from_window(window, prev_window=prev_window, history=history)
                feat_df = pd.DataFrame([feat_dict], columns=FEATURE_NAMES)
                X_scaled = self.feature_pipeline.transform(feat_df)

                # Class probabilities
                probs = self.classifier.predict_proba(X_scaled)[0]
                classes = self.classifier.classes_
                prob_dict = {str(c): float(p) for c, p in zip(classes, probs)}

                pred_idx = int(np.argmax(probs))
                pred_label = str(classes[pred_idx])
                conf = float(probs[pred_idx])

                # Anomaly detection
                is_anom = False
                anom_score = 0.0
                if self.anomaly_detector:
                    is_anom = bool(self.anomaly_detector.predict(X_scaled)[0] == 1)
                    anom_score = float(self.anomaly_detector.score_samples(X_scaled)[0])

                explanation = (
                    f"Predicted activity pattern '{pred_label}' ({conf*100:.1f}% confidence) "
                    f"via {self.classifier.model_name} (v{self.classifier.model_version})."
                )

                return PatternInferenceResult(
                    window_index=window.window_index,
                    window_start=window.window_start,
                    window_end=window.window_end,
                    predicted_pattern=pred_label,
                    confidence=conf,
                    probabilities=prob_dict,
                    is_anomaly=is_anom,
                    anomaly_score=anom_score,
                    inference_mode="ml_model",
                    model_version=self.classifier.model_version,
                    explanation=explanation,
                )
            except Exception as exc:
                logger.warning("ML inference failed (%s); falling back to rule baseline for window %d", exc, window.window_index)

        # Fallback Heuristic Baseline Mode
        return self._predict_rule_baseline(window)

    def _predict_rule_baseline(self, window: SynchronizedWindow) -> PatternInferenceResult:
        """Deterministic heuristic fallback when no trained ML model is available."""
        has_v = window.has_visual_data
        has_a = window.has_audio_data
        v_pres = window.visual_presence_ratio if has_v else 0.0
        v_mov = window.movement_level if has_v else 0.0
        a_act = window.audio_activity_ratio if has_a else 0.0

        # Heuristic rules mapping observable features to activity pattern
        if not has_v or v_pres < 0.20:
            pred = "empty_or_inactive"
            conf = 0.85
        elif a_act >= 0.55 and v_mov >= 0.25:
            pred = "interactive_discussion"
            conf = 0.80
        elif a_act >= 0.40 and v_mov < 0.25:
            pred = "lecture_presentation"
            conf = 0.80
        elif a_act < 0.15 and v_mov < 0.20:
            pred = "quiet_study_or_work"
            conf = 0.85
        elif v_mov >= 0.50:
            pred = "break_or_transition"
            conf = 0.75
        else:
            pred = "lecture_presentation"
            conf = 0.60

        # Synthetic probability distribution centered on predicted class
        probs: Dict[str, float] = {}
        rem = (1.0 - conf) / (len(ACTIVITY_PATTERN_CLASSES) - 1)
        for c in ACTIVITY_PATTERN_CLASSES:
            probs[c] = conf if c == pred else rem

        # Anomaly heuristic: extreme clipping or severe blur
        is_anom = bool(
            window.audio_clipping_ratio > 0.05
            or (window.visual_quality_score < 0.30 and has_v)
            or (window.audio_snr_db < 6.0 and has_a and a_act > 0.3)
        )
        anom_score = 0.85 if is_anom else 0.10

        explanation = (
            f"Pattern '{pred}' inferred using baseline deterministic rule heuristics "
            "(No trained machine learning model loaded)."
        )

        return PatternInferenceResult(
            window_index=window.window_index,
            window_start=window.window_start,
            window_end=window.window_end,
            predicted_pattern=pred,
            confidence=conf,
            probabilities=probs,
            is_anomaly=is_anom,
            anomaly_score=anom_score,
            inference_mode="baseline_rule_heuristic",
            model_version=None,
            explanation=explanation,
        )

    def predict_session(
        self,
        windows: List[SynchronizedWindow],
    ) -> List[PatternInferenceResult]:
        """Predict activity patterns for an entire chronological session."""
        results: List[PatternInferenceResult] = []
        history: List[SynchronizedWindow] = []

        for i, win in enumerate(windows):
            prev_win = windows[i - 1] if i > 0 else None
            res = self.predict_window(win, prev_window=prev_win, history=history)
            results.append(res)
            history.append(win)

        return results

