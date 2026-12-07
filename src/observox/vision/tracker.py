"""Anonymous face tracking module using advanced ByteTrack-style two-stage association.

Maintains spatial track continuity across frames without facial recognition or
biometric feature extraction. Implements constant velocity motion extrapolation,
two-stage IoU association (high & low confidence detection matching), occlusion
recovery, duplicate track suppression, and track lifecycle state machines.
"""

from __future__ import annotations

from enum import Enum
import math
from typing import Any, Dict, List, Optional, Set, Tuple

from observox.config.logging_config import get_logger
from observox.core.schemas.vision import (
    FaceBoundingBox,
    RawDetection,
    TrackedParticipant,
    TrackingFrameResult,
)

logger = get_logger("observox.vision.tracker")


class TrackState(str, Enum):
    """Lifecycle state of an anonymous participant track."""

    NEW = "new"
    TRACKED = "active"
    LOST = "temporary_lost"
    REMOVED = "inactive"


class InternalTrack:
    """Internal state representation for an anonymous track with velocity estimation."""

    def __init__(
        self,
        track_id: int,
        bbox: FaceBoundingBox,
        confidence: float,
        timestamp: float,
    ) -> None:
        self.track_id = track_id
        self.bbox = bbox
        self.predicted_bbox = bbox
        self.confidence = confidence
        self.first_seen = timestamp
        self.last_seen = timestamp
        self.inactive_frames = 0
        self.total_detections = 1
        self.status = TrackState.TRACKED
        self.movement_distance = 0.0
        self.history: List[Tuple[float, float, float]] = [(timestamp, bbox.center[0], bbox.center[1])]

        # Velocity in pixels/frame (center_x, center_y, width, height)
        self.vx: float = 0.0
        self.vy: float = 0.0
        self.vw: float = 0.0
        self.vh: float = 0.0
        self.occlusion_recovery_count: int = 0

    def predict(self) -> FaceBoundingBox:
        """Extrapolate bounding box to current frame using estimated velocity."""
        cx, cy = self.bbox.center
        pred_cx = cx + self.vx
        pred_cy = cy + self.vy
        pred_w = max(10, self.bbox.w + self.vw)
        pred_h = max(10, self.bbox.h + self.vh)

        pred_x = int(round(pred_cx - pred_w / 2.0))
        pred_y = int(round(pred_cy - pred_h / 2.0))

        self.predicted_bbox = FaceBoundingBox(
            x=max(0, pred_x),
            y=max(0, pred_y),
            w=int(pred_w),
            h=int(pred_h),
            norm_x=self.bbox.norm_x,
            norm_y=self.bbox.norm_y,
            norm_w=self.bbox.norm_w,
            norm_h=self.bbox.norm_h,
        )
        return self.predicted_bbox

    def update(self, det: RawDetection, timestamp: float) -> None:
        """Update track with matched detection and recalculate smooth velocity."""
        old_cx, old_cy = self.bbox.center
        new_cx, new_cy = det.bbox.center
        dist = math.sqrt((new_cx - old_cx) ** 2 + (new_cy - old_cy) ** 2)

        # Smooth velocity update with alpha=0.6
        alpha = 0.6
        inst_vx = new_cx - old_cx
        inst_vy = new_cy - old_cy
        inst_vw = det.bbox.w - self.bbox.w
        inst_vh = det.bbox.h - self.bbox.h

        self.vx = alpha * inst_vx + (1.0 - alpha) * self.vx
        self.vy = alpha * inst_vy + (1.0 - alpha) * self.vy
        self.vw = alpha * inst_vw + (1.0 - alpha) * self.vw
        self.vh = alpha * inst_vh + (1.0 - alpha) * self.vh

        if self.status == TrackState.LOST:
            self.occlusion_recovery_count += 1

        self.bbox = det.bbox
        self.predicted_bbox = det.bbox
        self.confidence = 0.7 * self.confidence + 0.3 * det.confidence
        self.last_seen = timestamp
        self.inactive_frames = 0
        self.total_detections += 1
        self.status = TrackState.TRACKED
        self.movement_distance += dist
        self.history.append((timestamp, new_cx, new_cy))
        if len(self.history) > 60:
            self.history.pop(0)

    def mark_lost(self, timestamp: float, max_inactive_frames: int, max_disappearance_seconds: float) -> None:
        """Mark track as temporarily lost and decay confidence."""
        self.inactive_frames += 1
        self.confidence *= 0.95
        gap_seconds = timestamp - self.last_seen

        if self.inactive_frames <= max_inactive_frames and gap_seconds <= max_disappearance_seconds:
            self.status = TrackState.LOST
            # Extrapolate spatial bounding box while lost
            self.bbox = self.predicted_bbox
        else:
            self.status = TrackState.REMOVED

    def to_schema(self) -> TrackedParticipant:
        """Convert internal track to public TrackedParticipant schema."""
        return TrackedParticipant(
            track_id=self.track_id,
            bbox=self.bbox,
            confidence=float(self.confidence),
            first_seen=self.first_seen,
            last_seen=self.last_seen,
            inactive_frames=self.inactive_frames,
            total_detections=self.total_detections,
            status=self.status.value,
            movement_distance=float(self.movement_distance),
            history=list(self.history),
        )


class AnonymousFaceTracker:
    """ByteTrack-style anonymous face tracker with two-stage association and occlusion recovery."""

    def __init__(
        self,
        iou_threshold: float = 0.3,
        max_inactive_frames: int = 15,
        max_disappearance_seconds: float = 2.0,
        high_score_threshold: float = 0.45,
        low_score_threshold: float = 0.15,
        duplicate_iou_threshold: float = 0.65,
    ) -> None:
        """Initialize anonymous tracker.

        Args:
            iou_threshold: Minimum IoU required for primary high-confidence association.
            max_inactive_frames: Consecutive frames without detection before track removal.
            max_disappearance_seconds: Maximum tolerated time gap for temporary disappearance recovery.
            high_score_threshold: Confidence boundary separating high vs low confidence detections.
            low_score_threshold: Minimum confidence boundary for secondary occlusion matching.
            duplicate_iou_threshold: Overlap boundary above which duplicate tracks are suppressed.
        """
        self.iou_threshold = iou_threshold
        self.max_inactive_frames = max_inactive_frames
        self.max_disappearance_seconds = max_disappearance_seconds
        self.high_score_threshold = high_score_threshold
        self.low_score_threshold = low_score_threshold
        self.duplicate_iou_threshold = duplicate_iou_threshold

        self._next_track_id: int = 1
        self._tracks: Dict[int, InternalTrack] = {}
        self._frame_index: int = 0

        # Telemetry metrics
        self.total_tracks_created: int = 0
        self.total_id_switches: int = 0
        self.total_occlusions_recovered: int = 0

    @property
    def next_track_id(self) -> int:
        """Get the next sequential track ID."""
        return self._next_track_id

    def update(
        self,
        detections: List[RawDetection],
        timestamp: float,
    ) -> TrackingFrameResult:
        """Update tracker state with detections from the current frame using ByteTrack two-stage matching.

        Args:
            detections: List of RawDetection objects from the FaceDetector.
            timestamp: Frame timestamp in seconds.

        Returns:
            TrackingFrameResult: Structured tracking results for the frame.
        """
        self._frame_index += 1

        # 1. Motion prediction for all existing tracks
        for track in self._tracks.values():
            track.predict()

        # 2. Partition detections into high and low confidence groups
        high_dets: List[Tuple[int, RawDetection]] = []
        low_dets: List[Tuple[int, RawDetection]] = []

        for idx, det in enumerate(detections):
            if det.confidence >= self.high_score_threshold:
                high_dets.append((idx, det))
            elif det.confidence >= self.low_score_threshold:
                low_dets.append((idx, det))

        # Candidate tracks: active and temporarily lost tracks
        candidate_track_ids = [
            tid
            for tid, t in self._tracks.items()
            if t.status in (TrackState.TRACKED, TrackState.LOST)
        ]

        matched_track_ids: Set[int] = set()
        matched_high_indices: Set[int] = set()

        # 3. Stage 1: Match high-confidence detections with existing tracks
        if candidate_track_ids and high_dets:
            candidates: List[Tuple[float, int, int]] = []
            for tid in candidate_track_ids:
                t = self._tracks[tid]
                for orig_idx, det in high_dets:
                    # Compare detection with predicted bounding box
                    score = t.predicted_bbox.iou(det.bbox)
                    if score >= self.iou_threshold:
                        candidates.append((score, tid, orig_idx))

            candidates.sort(key=lambda x: x[0], reverse=True)

            for score, tid, orig_idx in candidates:
                if tid in matched_track_ids or orig_idx in matched_high_indices:
                    continue
                matched_track_ids.add(tid)
                matched_high_indices.add(orig_idx)

                det = detections[orig_idx]
                if self._tracks[tid].status == TrackState.LOST:
                    self.total_occlusions_recovered += 1
                self._tracks[tid].update(det, timestamp)

        # 4. Stage 2: Match remaining unmatched tracks with low-confidence detections (Occlusion Recovery)
        unmatched_track_ids = [tid for tid in candidate_track_ids if tid not in matched_track_ids]
        matched_low_indices: Set[int] = set()

        if unmatched_track_ids and low_dets:
            secondary_candidates: List[Tuple[float, int, int]] = []
            for tid in unmatched_track_ids:
                t = self._tracks[tid]
                for orig_idx, det in low_dets:
                    # Use slightly more forgiving IoU threshold for secondary matching
                    score = t.predicted_bbox.iou(det.bbox)
                    if score >= max(0.20, self.iou_threshold * 0.70):
                        secondary_candidates.append((score, tid, orig_idx))

            secondary_candidates.sort(key=lambda x: x[0], reverse=True)

            for score, tid, orig_idx in secondary_candidates:
                if tid in matched_track_ids or orig_idx in matched_low_indices:
                    continue
                matched_track_ids.add(tid)
                matched_low_indices.add(orig_idx)

                det = detections[orig_idx]
                if self._tracks[tid].status == TrackState.LOST:
                    self.total_occlusions_recovered += 1
                self._tracks[tid].update(det, timestamp)

        # 5. Handle remaining unmatched tracks (transition to LOST or REMOVED)
        for tid in candidate_track_ids:
            if tid not in matched_track_ids:
                self._tracks[tid].mark_lost(
                    timestamp=timestamp,
                    max_inactive_frames=self.max_inactive_frames,
                    max_disappearance_seconds=self.max_disappearance_seconds,
                )

        # Increment inactive_frames for already-removed tracks waiting to be purged
        for tid, t in self._tracks.items():
            if tid not in candidate_track_ids and t.status == TrackState.REMOVED:
                t.inactive_frames += 1

        # 6. Initialize new tracks from unmatched high-confidence detections
        for orig_idx, det in high_dets:
            if orig_idx not in matched_high_indices:
                # Check for duplicate track assignment before creating new ID
                is_duplicate = False
                for tid, t in self._tracks.items():
                    if t.status == TrackState.TRACKED and t.bbox.iou(det.bbox) > self.duplicate_iou_threshold:
                        is_duplicate = True
                        break

                if not is_duplicate:
                    new_id = self._next_track_id
                    self._next_track_id += 1
                    self.total_tracks_created += 1

                    # Check if this new track appears in the spatial position of a recently lost track (potential ID switch)
                    for tid, t in self._tracks.items():
                        if t.status == TrackState.LOST:
                            cx, cy = t.bbox.center
                            ncx, ncy = det.bbox.center
                            dist = math.sqrt((ncx - cx) ** 2 + (ncy - cy) ** 2)
                            if dist < 60.0:
                                self.total_id_switches += 1
                                break

                    new_track = InternalTrack(
                        track_id=new_id,
                        bbox=det.bbox,
                        confidence=det.confidence,
                        timestamp=timestamp,
                    )
                    self._tracks[new_id] = new_track
                    logger.debug("New participant track assigned: ID #%d", new_id)

        # 7. Duplicate Track Suppression (NMS across active tracks)
        active_tids = [tid for tid, t in self._tracks.items() if t.status == TrackState.TRACKED]
        for i in range(len(active_tids)):
            tid1 = active_tids[i]
            if tid1 not in self._tracks:
                continue
            for j in range(i + 1, len(active_tids)):
                tid2 = active_tids[j]
                if tid2 not in self._tracks:
                    continue
                t1 = self._tracks[tid1]
                t2 = self._tracks[tid2]
                if t1.bbox.iou(t2.bbox) > self.duplicate_iou_threshold:
                    # Retain the track with more detections / earlier origin
                    if t1.total_detections >= t2.total_detections:
                        t2.status = TrackState.REMOVED
                    else:
                        t1.status = TrackState.REMOVED

        # 8. Purge obsolete inactive tracks
        purge_limit = self.max_inactive_frames * 3
        to_remove = [
            tid
            for tid, t in self._tracks.items()
            if t.status == TrackState.REMOVED and t.inactive_frames > purge_limit
        ]
        for tid in to_remove:
            del self._tracks[tid]

        # 9. Build structured schema output
        all_schemas = [t.to_schema() for t in self._tracks.values()]
        active_list = [s for s in all_schemas if s.status == "active"]
        lost_list = [s for s in all_schemas if s.status == "temporary_lost"]

        return TrackingFrameResult(
            timestamp=timestamp,
            frame_index=self._frame_index,
            active_tracks=active_list,
            lost_tracks=lost_list,
            all_tracks=all_schemas,
            active_count=len(active_list),
            raw_detection_count=len(detections),
        )

    def get_tracks(self) -> List[TrackedParticipant]:
        """Return all currently managed tracks as schemas."""
        return [t.to_schema() for t in self._tracks.values()]

    def get_reliability_metrics(self) -> Dict[str, Any]:
        """Return tracking reliability and stability diagnostics."""
        active_cnt = sum(1 for t in self._tracks.values() if t.status == TrackState.TRACKED)
        lost_cnt = sum(1 for t in self._tracks.values() if t.status == TrackState.LOST)
        lifespans = [t.last_seen - t.first_seen for t in self._tracks.values()]
        avg_lifespan = float(sum(lifespans) / len(lifespans)) if lifespans else 0.0

        return {
            "total_tracks_created": self.total_tracks_created,
            "active_tracks_count": active_cnt,
            "lost_tracks_count": lost_cnt,
            "total_id_switches": self.total_id_switches,
            "occlusions_recovered": self.total_occlusions_recovered,
            "average_track_lifespan_seconds": round(avg_lifespan, 2),
        }

    def reset(self) -> None:
        """Reset all tracked participants, counters, and telemetry metrics."""
        self._tracks.clear()
        self._next_track_id = 1
        self._frame_index = 0
        self.total_tracks_created = 0
        self.total_id_switches = 0
        self.total_occlusions_recovered = 0
        logger.info("AnonymousFaceTracker reset to initial state.")
