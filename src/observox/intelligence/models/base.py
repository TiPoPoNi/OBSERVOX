"""Base model interfaces and serialization metadata schemas."""

from __future__ import annotations

import abc
import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
import joblib

from observox.config.logging_config import get_logger
from observox.intelligence.feature_engineering import (
    FEATURE_NAMES,
    FEATURE_SCHEMA_VERSION,
)

logger = get_logger("observox.intelligence.models.base")


class BaseMultimodalModel(abc.ABC):
    """Abstract base class for all OBSERVOX machine learning models."""

    def __init__(
        self,
        model_name: str,
        model_version: str = "1.0.0",
        feature_schema_version: str = FEATURE_SCHEMA_VERSION,
    ) -> None:
        self.model_name = model_name
        self.model_version = model_version
        self.feature_schema_version = feature_schema_version
        self.feature_names = list(FEATURE_NAMES)
        self.classes_: List[str] = []
        self.is_fitted_: bool = False
        self.trained_at: Optional[str] = None
        self.training_metrics: Dict[str, Any] = {}
        self.hyperparameters: Dict[str, Any] = {}

    @abc.abstractmethod
    def fit(self, X: Any, y: Any = None) -> "BaseMultimodalModel":
        """Fit model on feature matrix X and optional targets y."""
        pass

    @abc.abstractmethod
    def predict(self, X: Any) -> Any:
        """Generate point predictions for feature matrix X."""
        pass

    def get_metadata(self) -> Dict[str, Any]:
        """Generate structured metadata dictionary for the model."""
        return {
            "model_name": self.model_name,
            "model_version": self.model_version,
            "feature_schema_version": self.feature_schema_version,
            "is_fitted": self.is_fitted_,
            "trained_at": self.trained_at,
            "classes": list(self.classes_),
            "feature_names": list(self.feature_names),
            "num_features": len(self.feature_names),
            "hyperparameters": dict(self.hyperparameters),
            "training_metrics": dict(self.training_metrics),
            "epistemic_disclaimer": (
                "Observable physical classroom activity patterns only. "
                "Does NOT infer or measure student attention, intelligence, internal cognitive states, or emotions."
            ),
        }

    def save(self, filepath: Union[str, Path]) -> None:
        """Save model artifact to disk."""
        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path)
        logger.info("Saved %s model artifact to %s", self.model_name, path)

    @classmethod
    def load(cls, filepath: Union[str, Path]) -> "BaseMultimodalModel":
        """Load model artifact from disk."""
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(f"Model artifact not found: {path}")
        model = joblib.load(path)
        if not isinstance(model, cls):
            raise TypeError(f"Loaded object is not a {cls.__name__}: {type(model)}")
        logger.info("Loaded %s (v%s) from %s", model.model_name, model.model_version, path)
        return model

