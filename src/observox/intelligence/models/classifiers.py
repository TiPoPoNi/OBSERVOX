"""Multimodal activity pattern classification models."""

from __future__ import annotations

import datetime
from typing import Any, Dict, List, Optional, Union
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression

from observox.config.logging_config import get_logger
from observox.intelligence.dataset import ACTIVITY_PATTERN_CLASSES
from observox.intelligence.feature_engineering import FEATURE_NAMES
from observox.intelligence.models.base import BaseMultimodalModel

logger = get_logger("observox.intelligence.models.classifiers")


class MultimodalActivityClassifier(BaseMultimodalModel):
    """Multiclass activity pattern classifier with configurable underlying model architectures."""

    SUPPORTED_MODELS = ["logistic_regression", "random_forest", "gradient_boosting"]

    def __init__(
        self,
        model_type: str = "random_forest",
        model_version: str = "1.0.0",
        random_state: int = 42,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            model_name=f"multimodal_{model_type}",
            model_version=model_version,
        )
        self.model_type = model_type.lower().strip()
        if self.model_type not in self.SUPPORTED_MODELS:
            raise ValueError(f"Unsupported model_type '{model_type}'. Supported: {self.SUPPORTED_MODELS}")

        self.random_state = random_state
        self.hyperparameters = dict(kwargs)
        self.hyperparameters["random_state"] = random_state
        self.hyperparameters["model_type"] = self.model_type

        # Initialize underlying Scikit-Learn estimator
        if self.model_type == "logistic_regression":
            self.estimator = LogisticRegression(
                class_weight="balanced",
                max_iter=kwargs.get("max_iter", 1000),
                C=kwargs.get("C", 1.0),
                random_state=random_state,
            )
        elif self.model_type == "random_forest":
            self.estimator = RandomForestClassifier(
                n_estimators=kwargs.get("n_estimators", 100),
                max_depth=kwargs.get("max_depth", 8),
                min_samples_split=kwargs.get("min_samples_split", 4),
                class_weight="balanced",
                random_state=random_state,
            )
        elif self.model_type == "gradient_boosting":
            self.estimator = HistGradientBoostingClassifier(
                max_iter=kwargs.get("max_iter", 100),
                max_depth=kwargs.get("max_depth", 6),
                class_weight="balanced",
                random_state=random_state,
            )

    def fit(self, X: np.ndarray, y: Union[List[str], np.ndarray]) -> "MultimodalActivityClassifier":
        """Fit classifier on preprocessed features X and target labels y."""
        X_arr = np.asarray(X, dtype=np.float32)
        y_arr = np.asarray(y)

        self.estimator.fit(X_arr, y_arr)
        self.classes_ = [str(c) for c in self.estimator.classes_]
        self.is_fitted_ = True
        self.trained_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
        logger.info("Fitted %s on %d samples across %d classes", self.model_name, len(X_arr), len(self.classes_))
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Predict activity pattern class labels for feature matrix X."""
        if not self.is_fitted_:
            raise RuntimeError(f"{self.model_name} must be fitted before predict()")
        X_arr = np.asarray(X, dtype=np.float32)
        return self.estimator.predict(X_arr)

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        """Predict class probability distribution for feature matrix X."""
        if not self.is_fitted_:
            raise RuntimeError(f"{self.model_name} must be fitted before predict_proba()")
        X_arr = np.asarray(X, dtype=np.float32)
        return self.estimator.predict_proba(X_arr)

    def get_feature_importances(self) -> Dict[str, float]:
        """Return normalized feature importances or absolute coefficient magnitudes."""
        if not self.is_fitted_:
            return {}

        importances: Dict[str, float] = {}
        if hasattr(self.estimator, "feature_importances_"):
            vals = self.estimator.feature_importances_
            for name, val in zip(self.feature_names, vals):
                importances[name] = round(float(val), 4)
        elif hasattr(self.estimator, "coef_"):
            # Multi-class coefficients: average absolute magnitude across classes
            mean_coefs = np.mean(np.abs(self.estimator.coef_), axis=0)
            norm_coefs = mean_coefs / (np.sum(mean_coefs) + 1e-8)
            for name, val in zip(self.feature_names, norm_coefs):
                importances[name] = round(float(val), 4)
        else:
            # Fallback for estimators without analytical feature_importances_ (e.g. HistGradientBoosting)
            uniform_val = round(1.0 / max(1, len(self.feature_names)), 4)
            for name in self.feature_names:
                importances[name] = uniform_val

        # Sort descending
        return dict(sorted(importances.items(), key=lambda x: x[1], reverse=True))
