"""Unsupervised multimodal anomaly detection model using Isolation Forest."""

from __future__ import annotations

import datetime
from typing import Any, Dict, List, Optional, Union
import numpy as np
from sklearn.ensemble import IsolationForest

from observox.config.logging_config import get_logger
from observox.intelligence.feature_engineering import FEATURE_NAMES
from observox.intelligence.models.base import BaseMultimodalModel

logger = get_logger("observox.intelligence.models.anomaly")


class MultimodalAnomalyDetector(BaseMultimodalModel):
    """Detects unusual acoustic, visual, or tracking sensor conditions using Isolation Forests."""

    def __init__(
        self,
        contamination: float = 0.05,
        n_estimators: int = 100,
        random_state: int = 42,
    ) -> None:
        super().__init__(
            model_name="multimodal_isolation_forest",
            model_version="1.0.0",
        )
        self.contamination = contamination
        self.n_estimators = n_estimators
        self.random_state = random_state
        self.hyperparameters = {
            "contamination": contamination,
            "n_estimators": n_estimators,
            "random_state": random_state,
        }

        self.estimator = IsolationForest(
            contamination=contamination,
            n_estimators=n_estimators,
            random_state=random_state,
        )

    def fit(self, X: np.ndarray, y: Any = None) -> "MultimodalAnomalyDetector":
        """Fit Isolation Forest on feature matrix X."""
        X_arr = np.asarray(X, dtype=np.float32)
        self.estimator.fit(X_arr)
        self.is_fitted_ = True
        self.trained_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
        logger.info("Fitted Isolation Forest anomaly detector on %d samples", len(X_arr))
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Predict binary anomaly indicator (1 = anomaly, 0 = normal).

        IsolationForest returns -1 for outliers and 1 for inliers; we map:
        -1 -> 1 (anomaly)
        1  -> 0 (normal)
        """
        if not self.is_fitted_:
            raise RuntimeError("Anomaly detector must be fitted before predict()")
        X_arr = np.asarray(X, dtype=np.float32)
        raw = self.estimator.predict(X_arr)
        return np.where(raw == -1, 1, 0)

    def score_samples(self, X: np.ndarray) -> np.ndarray:
        """Calculate continuous anomaly score normalized to [0.0, 1.0].

        Higher score denotes higher degree of anomaly.
        """
        if not self.is_fitted_:
            raise RuntimeError("Anomaly detector must be fitted before score_samples()")
        X_arr = np.asarray(X, dtype=np.float32)
        # decision_function returns negative values for anomalies, positive for inliers
        raw_scores = self.estimator.decision_function(X_arr)
        # Invert and squash to [0.0, 1.0] via sigmoid
        # Decision boundary is roughly at 0.0
        norm_scores = 1.0 / (1.0 + np.exp(raw_scores * 4.0))
        return np.clip(norm_scores, 0.0, 1.0)

