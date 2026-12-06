"""Multimodal signal fusion, temporal synchronization, and activity scoring package."""

from observox.core.schemas.fusion import (
    ModalityFeatureContract,
    SessionActivityReport,
    SynchronizedWindow,
    WindowActivityScore,
)
from observox.fusion.confidence_fusion import (
    classify_activity_label,
    compute_dynamic_modality_weights,
    compute_modality_agreement,
    rebalance_modality_weights,
)
from observox.fusion.feature_fusion import (
    ConfidenceAwareFusionEngine,
    EarlyFusionEngine,
    LateFusionEngine,
    MultimodalFusionEngine,
)
from observox.fusion.synchronizer import (
    MultimodalStreamBuffer,
    MultimodalSynchronizer,
)

__all__ = [
    "MultimodalFusionEngine",
    "EarlyFusionEngine",
    "LateFusionEngine",
    "ConfidenceAwareFusionEngine",
    "MultimodalSynchronizer",
    "MultimodalStreamBuffer",
    "ModalityFeatureContract",
    "SynchronizedWindow",
    "WindowActivityScore",
    "SessionActivityReport",
    "classify_activity_label",
    "rebalance_modality_weights",
    "compute_dynamic_modality_weights",
    "compute_modality_agreement",
]
