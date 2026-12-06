"""Multimodal signal fusion and activity proxy scoring module.

Backward-compatibility shim re-exporting from observox.fusion.feature_fusion and synchronizer.
"""

from __future__ import annotations

from observox.fusion.feature_fusion import (
    WindowActivityScore,
    SessionActivityReport,
    MultimodalFusionEngine,
)
from observox.fusion.synchronizer import SynchronizedWindow

__all__ = [
    "WindowActivityScore",
    "SessionActivityReport",
    "MultimodalFusionEngine",
    "SynchronizedWindow",
]
