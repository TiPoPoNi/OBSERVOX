"""Domain interfaces and protocols."""

from observox.core.interfaces.repository_interfaces import (
    IAttendanceRepository,
    ISessionRepository,
)
from observox.core.interfaces.subsystem_interfaces import (
    IAttendanceEngine,
    IAudioAnalyzer,
    IFaceDetector,
    IFaceTracker,
    IFusionEngine,
    IMultimodalSynchronizer,
    IRecommendationEngine,
)

__all__ = [
    "IAttendanceEngine",
    "IAttendanceRepository",
    "IAudioAnalyzer",
    "IFaceDetector",
    "IFaceTracker",
    "IFusionEngine",
    "IMultimodalSynchronizer",
    "IRecommendationEngine",
    "ISessionRepository",
]

