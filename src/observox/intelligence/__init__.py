"""Multimodal Machine Learning and Activity Pattern Recognition Subsystem.

Provides reproducible feature engineering, session-level leakage-free datasets,
interpretable ML classifiers, anomaly detection, and evaluation pipelines.
Enforces strict epistemic safeguards: observable activity patterns are physical
behavior proxies, NOT internal cognitive, affective, or comprehension states.
"""

from observox.intelligence.feature_engineering import (
    FEATURE_NAMES,
    FEATURE_SCHEMA_VERSION,
    MultimodalFeatureExtractor,
    MultimodalFeaturePipeline,
)
from observox.intelligence.inference import MLInferenceEngine

__all__ = [
    "FEATURE_NAMES",
    "FEATURE_SCHEMA_VERSION",
    "MultimodalFeatureExtractor",
    "MultimodalFeaturePipeline",
    "MLInferenceEngine",
]

