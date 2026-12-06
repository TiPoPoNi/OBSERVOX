"""Unit tests for Phase 2 Advanced Vision Engine.

Tests CLAHE contrast enhancement, blur/lighting diagnostics, camera calibration,
ByteTrack two-stage association, occlusion recovery, duplicate suppression,
and aggregate movement heatmaps.
"""

import cv2
import numpy as np
import pytest

from observox.core.schemas.vision import FaceBoundingBox, RawDetection
from observox.vision.analytics import (
    AggregateMovementHeatmap,
    DetectionConfidenceTracker,
)
from observox.vision.calibration import CameraQualityAssessor, CameraQualityReport
from observox.vision.confidence import (
    enhance_lighting_clahe,
    evaluate_frame_blur,
    evaluate_frame_lighting,
    evaluate_lighting_detailed,
)
from observox.vision.tracker import AnonymousFaceTracker, TrackState


def make_raw_detection(
    x: int, y: int, w: int = 60, h: int = 60, confidence: float = 0.9, timestamp: float = 0.0
) -> RawDetection:
    """Helper to create a test RawDetection."""
    bbox = FaceBoundingBox(
        x=x,
        y=y,
        w=w,
        h=h,
        norm_x=x / 640.0,
        norm_y=y / 480.0,
        norm_w=w / 640.0,
        norm_h=h / 480.0,
    )
    return RawDetection(bbox=bbox, confidence=confidence, timestamp=timestamp)


def test_lighting_diagnostics_and_clahe_enhancement() -> None:
    """Verify detailed lighting evaluation and CLAHE contrast improvement."""
    # 1. Normal well-lit synthetic frame with realistic dynamic range
    normal_frame = np.full((480, 640, 3), 128, dtype=np.uint8)
    normal_frame[::2, :] = 80
    normal_frame[1::2, :] = 175
    info_normal = evaluate_lighting_detailed(normal_frame)
    assert info_normal["status"] == "optimal"
    assert info_normal["is_acceptable"] is True

    # 2. Severely underexposed frame
    dark_frame = np.full((480, 640, 3), 15, dtype=np.uint8)
    info_dark = evaluate_lighting_detailed(dark_frame)
    assert info_dark["status"] == "underexposed"
    assert info_dark["is_acceptable"] is False

    # 3. CLAHE enhancement boosts luminance and contrast
    enhanced_dark = enhance_lighting_clahe(dark_frame)
    info_enhanced = evaluate_lighting_detailed(enhanced_dark)
    assert info_enhanced["mean_luminance"] >= info_dark["mean_luminance"]


def test_blur_detection() -> None:
    """Verify Laplacian edge variance correctly distinguishes sharp vs blurred frames."""
    # Create sharp synthetic frame with high-frequency checkers
    sharp_frame = np.zeros((300, 300, 3), dtype=np.uint8)
    sharp_frame[::10, :] = 255
    sharp_frame[:, ::10] = 255

    is_blurred_sharp, score_sharp = evaluate_frame_blur(sharp_frame, blur_threshold=60.0)
    assert is_blurred_sharp is False
    assert score_sharp > 60.0

    # Heavily blur the frame with Gaussian filter
    blurred_frame = cv2.GaussianBlur(sharp_frame, (31, 31), 10.0)
    is_blurred_blur, score_blur = evaluate_frame_blur(blurred_frame, blur_threshold=60.0)
    assert is_blurred_blur is True
    assert score_blur < score_sharp


def test_camera_calibration_and_positioning_guidance() -> None:
    """Verify CameraQualityAssessor produces structured diagnostics and actionable recommendations."""
    assessor = CameraQualityAssessor(min_blur_score=60.0)

    # Empty frame test
    rep_empty = assessor.assess_frame(None)
    assert rep_empty.is_ready_for_session is False
    assert "empty" in rep_empty.lighting_status

    # Normal frame with 1 well-positioned face
    frame = np.full((480, 640, 3), 120, dtype=np.uint8)
    # Add sharp gradient to avoid blur flag
    frame[50:200, 50:200] = 220
    det = make_raw_detection(x=200, y=150, w=100, h=100)

    report = assessor.assess_frame(frame, detected_faces=[det])
    assert report.resolution == (640, 480)
    assert report.aspect_ratio == "4:3"
    assert report.face_count == 1
    assert report.positioning_status == "optimal"


def test_bytetrack_two_stage_association_recovers_occluded_faces() -> None:
    """Verify ByteTrack Stage 2 recovers turned or occluded faces via low-confidence matching."""
    tracker = AnonymousFaceTracker(
        iou_threshold=0.3,
        high_score_threshold=0.50,
        low_score_threshold=0.20,
    )

    # Frame 1: High confidence face detected (Score 0.90)
    res1 = tracker.update([make_raw_detection(100, 100, confidence=0.90, timestamp=0.0)], timestamp=0.0)
    assert res1.active_count == 1
    assert res1.active_tracks[0].track_id == 1

    # Frame 2: Face turns away; confidence drops to 0.30 (below high threshold 0.50, but above low threshold 0.20)
    # A standard IoU tracker would lose this track or assign a new ID. ByteTrack matches it in Stage 2!
    low_conf_det = make_raw_detection(104, 102, confidence=0.30, timestamp=0.1)
    res2 = tracker.update([low_conf_det], timestamp=0.1)

    assert res2.active_count == 1
    assert res2.active_tracks[0].track_id == 1  # Track ID preserved!
    assert tracker.next_track_id == 2  # No spurious new track created!


def test_bytetrack_motion_prediction_handles_motion_gaps() -> None:
    """Verify velocity extrapolation maintains high IoU across a temporary 1-frame disappearance."""
    tracker = AnonymousFaceTracker(iou_threshold=0.3)

    # Frame 1: x = 100
    tracker.update([make_raw_detection(100, 100, timestamp=0.0)], timestamp=0.0)
    # Frame 2: x = 120 (vx ~ 20px/frame)
    tracker.update([make_raw_detection(120, 100, timestamp=0.1)], timestamp=0.1)

    # Frame 3: Missing frame (occlusion / looking down)
    res3 = tracker.update([], timestamp=0.2)
    assert res3.active_count == 0
    assert len(res3.lost_tracks) == 1

    # Frame 4: Reappears at x = 160 (consistent with velocity)
    res4 = tracker.update([make_raw_detection(160, 100, timestamp=0.3)], timestamp=0.3)
    assert res4.active_count == 1
    assert res4.active_tracks[0].track_id == 1  # Continuous track maintained
    assert tracker.total_occlusions_recovered >= 1


def test_duplicate_track_suppression() -> None:
    """Verify overlapping duplicate detections or tracks are suppressed to avoid duplicate counts."""
    tracker = AnonymousFaceTracker(duplicate_iou_threshold=0.60)

    # Frame 1: Initial single face
    tracker.update([make_raw_detection(100, 100, w=80, h=80, timestamp=0.0)], timestamp=0.0)

    # Frame 2: Detector produces two heavily overlapping bounding boxes for the same face (IoU > 0.60)
    det1 = make_raw_detection(100, 100, w=80, h=80, timestamp=0.1)
    det2 = make_raw_detection(105, 105, w=80, h=80, timestamp=0.1)

    res = tracker.update([det1, det2], timestamp=0.1)
    # The duplicate should be rejected or suppressed; only 1 active track permitted
    assert res.active_count == 1


def test_aggregate_movement_heatmap() -> None:
    """Verify aggregate spatial occupancy grid accumulates without biometric identity data."""
    heatmap = AggregateMovementHeatmap(grid_width=16, grid_height=12)

    # Create dummy tracks in left and right halves
    det_left = make_raw_detection(100, 100, timestamp=0.0)
    det_right = make_raw_detection(500, 300, timestamp=0.0)
    tracker = AnonymousFaceTracker()
    res = tracker.update([det_left, det_right], timestamp=0.0)

    heatmap.add_occupancy_frame(res.active_tracks)
    matrix = heatmap.get_normalized_heatmap()

    assert matrix.shape == (12, 16)
    assert float(np.max(matrix)) == pytest.approx(1.0)
    assert float(np.min(matrix)) >= 0.0

    # JSON export format
    list_matrix = heatmap.to_matrix_list()
    assert len(list_matrix) == 12
    assert len(list_matrix[0]) == 16


def test_detection_confidence_trends() -> None:
    """Verify time-binned detection confidence calculations."""
    tracker = DetectionConfidenceTracker(window_seconds=5.0)

    # Window 1 (0 to 5s)
    tracker.add_sample(1.0, 0.90)
    tracker.add_sample(2.0, 0.80)
    tracker.add_sample(4.0, 0.85)

    # Window 2 (5 to 10s)
    tracker.add_sample(6.0, 0.70)
    tracker.add_sample(8.0, 0.60)

    trends = tracker.get_timeline_trends(total_duration_seconds=10.0)
    assert len(trends) == 2
    assert trends[0]["window_start"] == 0.0
    assert trends[0]["mean_confidence"] == pytest.approx(0.85, abs=0.01)
    assert trends[0]["sample_count"] == 3
    assert trends[1]["mean_confidence"] == pytest.approx(0.65, abs=0.01)
    assert trends[1]["sample_count"] == 2
