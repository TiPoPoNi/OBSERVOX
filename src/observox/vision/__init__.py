"""Computer vision, face detection, and anonymous tracking package."""

from observox.vision.analytics import (
    AggregateMovementHeatmap,
    DetectionConfidenceTracker,
    TrackingReliabilitySummary,
)
from observox.vision.calibration import (
    CameraQualityAssessor,
    CameraQualityReport,
)
from observox.vision.capture import VideoSource, annotate_frame
from observox.vision.confidence import (
    enhance_lighting_clahe,
    evaluate_frame_blur,
    evaluate_frame_lighting,
    evaluate_lighting_detailed,
)
from observox.vision.detector import FaceDetectorWrapper
from observox.vision.presence import PresenceAttendanceEngine
from observox.vision.tracker import AnonymousFaceTracker, TrackState

__all__ = [
    "AggregateMovementHeatmap",
    "AnonymousFaceTracker",
    "CameraQualityAssessor",
    "CameraQualityReport",
    "DetectionConfidenceTracker",
    "FaceDetectorWrapper",
    "PresenceAttendanceEngine",
    "TrackState",
    "TrackingReliabilitySummary",
    "VideoSource",
    "annotate_frame",
    "enhance_lighting_clahe",
    "evaluate_frame_blur",
    "evaluate_frame_lighting",
    "evaluate_lighting_detailed",
]
