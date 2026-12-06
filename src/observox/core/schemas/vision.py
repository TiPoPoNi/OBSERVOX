"""Computer vision and face tracking domain schemas."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class FaceBoundingBox:
    """Bounding box coordinates in pixel and normalized units."""

    x: int
    y: int
    w: int
    h: int
    norm_x: float = 0.0
    norm_y: float = 0.0
    norm_w: float = 0.0
    norm_h: float = 0.0

    @property
    def x2(self) -> int:
        """Right coordinate in pixels."""
        return self.x + self.w

    @property
    def y2(self) -> int:
        """Bottom coordinate in pixels."""
        return self.y + self.h

    @property
    def area(self) -> float:
        """Area in square pixels."""
        return float(self.w * self.h)

    @property
    def center(self) -> Tuple[float, float]:
        """Center coordinate (cx, cy) in pixels."""
        return (self.x + self.w / 2.0, self.y + self.h / 2.0)

    def iou(self, other: "FaceBoundingBox") -> float:
        """Compute Intersection over Union (IoU) with another bounding box.

        Args:
            other: Comparison FaceBoundingBox.

        Returns:
            float: IoU value between 0.0 and 1.0.
        """
        inter_x1 = max(self.x, other.x)
        inter_y1 = max(self.y, other.y)
        inter_x2 = min(self.x2, other.x2)
        inter_y2 = min(self.y2, other.y2)

        inter_w = max(0, inter_x2 - inter_x1)
        inter_h = max(0, inter_y2 - inter_y1)
        inter_area = float(inter_w * inter_h)

        if inter_area <= 0.0:
            return 0.0

        union_area = self.area + other.area - inter_area
        if union_area <= 0.0:
            return 0.0

        return inter_area / union_area


@dataclass
class RawDetection:
    """Structured detection event from the detector before track association."""

    bbox: FaceBoundingBox
    confidence: float
    timestamp: float


@dataclass
class TrackedParticipant:
    """Represents an ongoing tracked face throughout a session."""

    track_id: int
    bbox: FaceBoundingBox
    confidence: float
    first_seen: float
    last_seen: float
    inactive_frames: int = 0
    total_detections: int = 1
    status: str = "active"  # "active", "temporary_lost", "inactive"
    movement_distance: float = 0.0
    history: List[Tuple[float, float, float]] = field(default_factory=list)  # (time, cx, cy)

    def to_dict(self) -> Dict[str, Any]:
        """Convert track state to dictionary representation."""
        cx, cy = self.bbox.center
        return {
            "track_id": self.track_id,
            "status": self.status,
            "confidence": round(self.confidence, 3),
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "inactive_frames": self.inactive_frames,
            "total_detections": self.total_detections,
            "movement_distance": round(self.movement_distance, 2),
            "bbox": {
                "x": self.bbox.x,
                "y": self.bbox.y,
                "w": self.bbox.w,
                "h": self.bbox.h,
                "norm_x": round(self.bbox.norm_x, 4),
                "norm_y": round(self.bbox.norm_y, 4),
                "norm_w": round(self.bbox.norm_w, 4),
                "norm_h": round(self.bbox.norm_h, 4),
                "center_x": round(cx, 1),
                "center_y": round(cy, 1),
            },
        }


@dataclass
class TrackingFrameResult:
    """Complete structured tracking output for a single processed frame."""

    timestamp: float
    frame_index: int
    active_tracks: List[TrackedParticipant]
    lost_tracks: List[TrackedParticipant]
    all_tracks: List[TrackedParticipant]
    active_count: int
    raw_detection_count: int

    def to_dict(self) -> Dict[str, Any]:
        """Convert frame result to dictionary."""
        return {
            "timestamp": self.timestamp,
            "frame_index": self.frame_index,
            "active_count": self.active_count,
            "raw_detection_count": self.raw_detection_count,
            "tracks": [t.to_dict() for t in self.all_tracks],
        }


@dataclass
class TrackingEvent:
    """A single face detection and tracking frame event for database auditing."""

    id: int
    session_id: str
    track_id: int
    timestamp: float
    bbox_x: float
    bbox_y: float
    bbox_w: float
    bbox_h: float
    confidence: float
    status: str = "active"

    def to_dict(self) -> Dict[str, Any]:
        """Convert tracking event to dictionary."""
        return {
            "id": self.id,
            "session_id": self.session_id,
            "track_id": self.track_id,
            "timestamp": self.timestamp,
            "bbox_x": self.bbox_x,
            "bbox_y": self.bbox_y,
            "bbox_w": self.bbox_w,
            "bbox_h": self.bbox_h,
            "confidence": self.confidence,
            "status": self.status,
        }

