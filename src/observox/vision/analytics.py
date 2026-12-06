"""Visual analytics module for aggregate heatmaps, confidence trends, and tracking reliability.

Focuses exclusively on aggregate classroom-level movement and detection health.
Explicitly avoids individual attention tracking or emotional classification.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from observox.core.schemas.vision import FaceBoundingBox, TrackedParticipant


@dataclass
class TrackingReliabilitySummary:
    """Summary metrics of tracking stability and continuity across a session."""

    total_unique_tracks: int
    mean_track_duration_seconds: float
    track_fragmentations: int
    estimated_id_switches: int
    mean_detection_confidence: float
    coverage_ratio: float

    def to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary."""
        return {
            "total_unique_tracks": self.total_unique_tracks,
            "mean_track_duration_seconds": round(self.mean_track_duration_seconds, 2),
            "track_fragmentations": self.track_fragmentations,
            "estimated_id_switches": self.estimated_id_switches,
            "mean_detection_confidence": round(self.mean_detection_confidence, 3),
            "coverage_ratio": round(self.coverage_ratio, 3),
        }


class AggregateMovementHeatmap:
    """Computes aggregate 2D spatial activity and presence heatmaps across classroom camera view.

    Maintains a normalized occupancy grid that aggregates physical presence and movement
    without tracking or storing individual student identities.
    """

    def __init__(self, grid_width: int = 32, grid_height: int = 24) -> None:
        """Initialize the spatial heatmap grid.

        Args:
            grid_width: Number of horizontal grid cells.
            grid_height: Number of vertical grid cells.
        """
        self.grid_width = grid_width
        self.grid_height = grid_height
        self._density_grid = np.zeros((grid_height, grid_width), dtype=np.float32)
        self._sample_count: int = 0

    def add_occupancy_frame(self, tracks: List[TrackedParticipant]) -> None:
        """Accumulate anonymous participant bounding box centers into the heatmap.

        Args:
            tracks: List of currently tracked participants in the frame.
        """
        if not tracks:
            return

        self._sample_count += 1
        for t in tracks:
            norm_cx = t.bbox.norm_x + t.bbox.norm_w / 2.0
            norm_cy = t.bbox.norm_y + t.bbox.norm_h / 2.0

            gx = int(min(self.grid_width - 1, max(0, norm_cx * self.grid_width)))
            gy = int(min(self.grid_height - 1, max(0, norm_cy * self.grid_height)))

            # Accumulate with Gaussian-like spatial spread (3x3 kernel)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = gy + dy, gx + dx
                    if 0 <= ny < self.grid_height and 0 <= nx < self.grid_width:
                        weight = 1.0 if (dx == 0 and dy == 0) else 0.5
                        self._density_grid[ny, nx] += weight

    def get_normalized_heatmap(self) -> np.ndarray:
        """Return normalized [0.0, 1.0] 2D numpy array of aggregate spatial activity.

        Returns:
            np.ndarray: 2D array of normalized densities with shape (grid_height, grid_width).
        """
        max_val = float(np.max(self._density_grid))
        if max_val <= 0.0:
            return np.zeros_like(self._density_grid)
        return self._density_grid / max_val

    def to_matrix_list(self) -> List[List[float]]:
        """Return heatmap as nested JSON-serializable list of floats."""
        normalized = self.get_normalized_heatmap()
        return [[round(float(val), 4) for val in row] for row in normalized]

    def reset(self) -> None:
        """Reset accumulated density grid."""
        self._density_grid.fill(0.0)
        self._sample_count = 0


class DetectionConfidenceTracker:
    """Tracks detection confidence trends across time windows."""

    def __init__(self, window_seconds: float = 5.0) -> None:
        """Initialize detection confidence tracker.

        Args:
            window_seconds: Duration of analytical binning window in seconds.
        """
        self.window_seconds = window_seconds
        self._samples: List[Tuple[float, float]] = []  # (timestamp, confidence)

    def add_sample(self, timestamp: float, confidence: float) -> None:
        """Record a detection confidence sample."""
        if confidence > 0.0:
            self._samples.append((timestamp, confidence))

    def get_timeline_trends(self, total_duration_seconds: float) -> List[Dict[str, Any]]:
        """Compute windowed mean detection confidence over the session duration.

        Args:
            total_duration_seconds: Total duration of session in seconds.

        Returns:
            List[Dict]: Binned timeline intervals with mean confidence and sample counts.
        """
        if total_duration_seconds <= 0.0 and self._samples:
            total_duration_seconds = max(s[0] for s in self._samples)

        trends: List[Dict[str, Any]] = []
        cur_start = 0.0

        while cur_start < total_duration_seconds:
            cur_end = min(total_duration_seconds, cur_start + self.window_seconds)
            window_confs = [
                conf for ts, conf in self._samples
                if cur_start <= ts < cur_end
            ]

            mean_conf = float(np.mean(window_confs)) if window_confs else 0.0
            trends.append({
                "window_start": round(cur_start, 1),
                "window_end": round(cur_end, 1),
                "mean_confidence": round(mean_conf, 3),
                "sample_count": len(window_confs),
            })
            cur_start += self.window_seconds

        return trends

    def reset(self) -> None:
        """Clear recorded samples."""
        self._samples.clear()

