"""Comparative Computer Vision Benchmark Suite for OBSERVOX.

Compares Baseline Greedy IoU Tracker vs Advanced ByteTrack-Style Tracker across
standardized classroom scenarios:
1. Multi-participant continuous tracking
2. Adverse / fluctuating lighting conditions
3. Intermittent face turn / partial occlusion (low detector confidence)
4. Crossing paths and spatial proximity
5. Temporary departures and reappearances

Also benchmarks MediaPipe face detection latency with and without CLAHE enhancement.
"""

from __future__ import annotations

import math
import sys
import time
import tracemalloc
from pathlib import Path
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from observox.config.settings import get_config
from observox.core.schemas.vision import FaceBoundingBox, RawDetection
from observox.vision.confidence import enhance_lighting_clahe, evaluate_frame_blur
from observox.vision.detector import FaceDetectorWrapper
from observox.vision.tracker import AnonymousFaceTracker


class BaselineGreedyTracker:
    """Baseline single-stage Greedy IoU Tracker (pre-Phase 2 implementation)."""

    def __init__(self, iou_threshold: float = 0.3, max_inactive_frames: int = 4) -> None:
        self.iou_threshold = iou_threshold
        self.max_inactive_frames = max_inactive_frames
        self._next_track_id: int = 1
        self._tracks: Dict[int, Any] = {}
        self.total_tracks_created: int = 0
        self.id_switches: int = 0

    def update(self, detections: List[RawDetection], timestamp: float) -> int:
        # Filter only high confidence (standard baseline behavior, drops < 0.50)
        high_dets = [d for d in detections if d.confidence >= 0.50]
        matched_tracks = set()
        matched_dets = set()

        if self._tracks and high_dets:
            candidates = []
            for tid, t in self._tracks.items():
                if t["status"] in ("active", "lost"):
                    for d_idx, d in enumerate(high_dets):
                        score = t["bbox"].iou(d.bbox)
                        if score >= self.iou_threshold:
                            candidates.append((score, tid, d_idx))

            candidates.sort(key=lambda x: x[0], reverse=True)
            for score, tid, d_idx in candidates:
                if tid in matched_tracks or d_idx in matched_dets:
                    continue
                matched_tracks.add(tid)
                matched_dets.add(d_idx)
                self._tracks[tid]["bbox"] = high_dets[d_idx].bbox
                self._tracks[tid]["last_seen"] = timestamp
                self._tracks[tid]["inactive"] = 0
                self._tracks[tid]["status"] = "active"

        # Unmatched tracks become lost / inactive
        for tid, t in list(self._tracks.items()):
            if tid not in matched_tracks:
                t["inactive"] += 1
                if t["inactive"] > self.max_inactive_frames:
                    t["status"] = "inactive"
                else:
                    t["status"] = "lost"

        # Unmatched high detections create new tracks
        for d_idx, d in enumerate(high_dets):
            if d_idx not in matched_dets:
                for tid, t in self._tracks.items():
                    if t["status"] == "inactive":
                        cx, cy = t["bbox"].center
                        dcx, dcy = d.bbox.center
                        if math.sqrt((dcx - cx) ** 2 + (dcy - cy) ** 2) < 60:
                            self.id_switches += 1
                            break

                nid = self._next_track_id
                self._next_track_id += 1
                self.total_tracks_created += 1
                self._tracks[nid] = {
                    "bbox": d.bbox,
                    "last_seen": timestamp,
                    "inactive": 0,
                    "status": "active",
                }

        return sum(1 for t in self._tracks.values() if t["status"] == "active")


def make_det(x: float, y: float, w: float = 60.0, h: float = 60.0, conf: float = 0.90, ts: float = 0.0) -> RawDetection:
    return RawDetection(
        bbox=FaceBoundingBox(
            x=int(x),
            y=int(y),
            w=int(w),
            h=int(h),
            norm_x=x / 640.0,
            norm_y=y / 480.0,
            norm_w=w / 640.0,
            norm_h=h / 480.0,
        ),
        confidence=conf,
        timestamp=ts,
    )


def generate_benchmark_scenarios() -> Dict[str, Tuple[List[List[RawDetection]], int]]:
    """Generate standardized synthetic classroom video test sequences and expected true participants."""
    scenarios: Dict[str, Tuple[List[List[RawDetection]], int]] = {}

    # Scenario 1: Multi-participant Continuous Tracking (5 people, 100 frames)
    frames_s1: List[List[RawDetection]] = []
    for f in range(100):
        t = f * 0.1
        frame_dets = []
        for p in range(5):
            x = 80.0 + p * 110.0 + math.sin(f * 0.05 + p) * 15.0
            y = 150.0 + math.cos(f * 0.04 + p) * 8.0
            frame_dets.append(make_det(x, y, conf=0.88, ts=t))
        frames_s1.append(frame_dets)
    scenarios["Multi-Participant Continuous (5 people)"] = (frames_s1, 5)

    # Scenario 2: Prolonged Face Turn / Partial Occlusion (3 people, detector drops to conf=0.30 for 5 consecutive frames)
    frames_s2: List[List[RawDetection]] = []
    for f in range(100):
        t = f * 0.1
        frame_dets = []
        for p in range(3):
            x = 120.0 + p * 160.0 + (f * 0.3)
            y = 180.0
            # From frame 25 to 30, participant 1 turns head: conf drops to 0.28
            is_occluded = (p == 1 and 25 <= f <= 30)
            conf = 0.28 if is_occluded else 0.92
            frame_dets.append(make_det(x, y, conf=conf, ts=t))
        frames_s2.append(frame_dets)
    scenarios["Occlusion & Head-Turn (Low Confidence Drop)"] = (frames_s2, 3)

    # Scenario 3: Crossing Paths (2 people walking past each other)
    frames_s3: List[List[RawDetection]] = []
    for f in range(100):
        t = f * 0.1
        x1 = 100.0 + f * 4.0
        x2 = 500.0 - f * 4.0
        frame_dets = [
            make_det(x1, 200.0, conf=0.90, ts=t),
            make_det(x2, 200.0, conf=0.90, ts=t),
        ]
        frames_s3.append(frame_dets)
    scenarios["Crossing Paths (Spatial Proximity)"] = (frames_s3, 2)

    # Scenario 4: Temporary Departure & Return (1 person leaves at f=30, returns at f=42)
    frames_s4: List[List[RawDetection]] = []
    for f in range(100):
        t = f * 0.1
        frame_dets = []
        frame_dets.append(make_det(150.0, 180.0, conf=0.90, ts=t))
        if not (30 <= f <= 42):
            frame_dets.append(make_det(350.0, 180.0, conf=0.90, ts=t))
        frames_s4.append(frame_dets)
    scenarios["Temporary Departure & Return"] = (frames_s4, 2)

    return scenarios


def run_benchmark() -> Dict[str, Any]:
    """Execute complete comparative benchmark and print structured results."""
    scenarios = generate_benchmark_scenarios()
    results: Dict[str, Any] = {
        "scenarios": {},
        "detector_benchmarks": {},
    }

    print("=" * 96)
    print("  OBSERVOX COMPUTER VISION COMPARATIVE BENCHMARK REPORT")
    print("  Comparing: Baseline Single-Stage IoU vs. Advanced ByteTrack Tracker")
    print("=" * 96)
    print(f"{'Scenario':<42} | {'Tracker':<10} | {'FPS':<8} | {'Latency':<8} | {'Tracks':<6} | {'ID Sw.':<6} | {'Status'}")
    print("-" * 96)

    for sc_name, (frames, expected_tracks) in scenarios.items():
        total_frames = len(frames)

        # 1. Benchmark Baseline Greedy Tracker
        base_tracker = BaselineGreedyTracker(max_inactive_frames=4)
        tracemalloc.start()
        start_t = time.perf_counter()
        for idx, f_dets in enumerate(frames):
            ts = idx * 0.1
            base_tracker.update(f_dets, ts)
        base_dur = time.perf_counter() - start_t
        _, base_peak_mem = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        base_fps = total_frames / base_dur if base_dur > 0 else 0.0
        base_lat_ms = (base_dur / total_frames) * 1000.0

        # 2. Benchmark Advanced ByteTrack Tracker
        byte_tracker = AnonymousFaceTracker(max_inactive_frames=8)
        tracemalloc.start()
        start_t = time.perf_counter()
        for idx, f_dets in enumerate(frames):
            ts = idx * 0.1
            byte_tracker.update(f_dets, ts)
        byte_dur = time.perf_counter() - start_t
        _, byte_peak_mem = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        byte_fps = total_frames / byte_dur if byte_dur > 0 else 0.0
        byte_lat_ms = (byte_dur / total_frames) * 1000.0

        base_status = "PERFECT" if base_tracker.total_tracks_created == expected_tracks else f"FRAGMENTED (+{base_tracker.total_tracks_created - expected_tracks})"
        byte_status = "PERFECT" if byte_tracker.total_tracks_created == expected_tracks else f"FRAGMENTED (+{byte_tracker.total_tracks_created - expected_tracks})"

        print(f"{sc_name:<42} | Baseline   | {base_fps:<8.1f} | {base_lat_ms:<6.3f}ms | {base_tracker.total_tracks_created:<6} | {base_tracker.id_switches:<6} | {base_status}")
        print(f"{'':<42} | ByteTrack  | {byte_fps:<8.1f} | {byte_lat_ms:<6.3f}ms | {byte_tracker.total_tracks_created:<6} | {byte_tracker.total_id_switches:<6} | {byte_status}")
        print("-" * 96)

        results["scenarios"][sc_name] = {
            "expected_tracks": expected_tracks,
            "baseline": {
                "fps": round(base_fps, 1),
                "latency_ms": round(base_lat_ms, 3),
                "tracks_created": base_tracker.total_tracks_created,
                "id_switches": base_tracker.id_switches,
                "peak_mem_kb": round(base_peak_mem / 1024.0, 1),
            },
            "bytetrack": {
                "fps": round(byte_fps, 1),
                "latency_ms": round(byte_lat_ms, 3),
                "tracks_created": byte_tracker.total_tracks_created,
                "id_switches": byte_tracker.total_id_switches,
                "occlusions_recovered": byte_tracker.total_occlusions_recovered,
                "peak_mem_kb": round(byte_peak_mem / 1024.0, 1),
            },
        }

    # 3. Detector Latency Benchmark (MediaPipe + CLAHE)
    cfg = get_config()
    model_path = cfg.storage.models_dir / "blaze_face_short_range.task"
    if model_path.exists():
        print("\n" + "=" * 96)
        print("  MEDIAPIPE DETECTOR & LIGHTING ENHANCEMENT BENCHMARK (50 frames)")
        print("=" * 96)

        with FaceDetectorWrapper(model_path, auto_enhance_lighting=False) as detector_std:
            # Generate sample test frames
            std_frame = np.full((480, 640, 3), 120, dtype=np.uint8)
            cv2.circle(std_frame, (320, 240), 50, (200, 200, 200), -1)

            # Warmup
            detector_std.detect_faces(std_frame)

            # Standard detection benchmark
            start_t = time.perf_counter()
            for _ in range(50):
                detector_std.detect_faces(std_frame)
            std_dur = time.perf_counter() - start_t
            std_lat_ms = (std_dur / 50.0) * 1000.0
            std_fps = 50.0 / std_dur

            # Low light + CLAHE detection benchmark
            dark_frame = np.full((480, 640, 3), 25, dtype=np.uint8)
            cv2.circle(dark_frame, (320, 240), 50, (70, 70, 70), -1)

            start_t = time.perf_counter()
            for _ in range(50):
                enhanced = enhance_lighting_clahe(dark_frame)
                detector_std.detect_faces(enhanced)
            clahe_dur = time.perf_counter() - start_t
            clahe_lat_ms = (clahe_dur / 50.0) * 1000.0
            clahe_fps = 50.0 / clahe_dur

            print(f"Standard MediaPipe Inference Latency : {std_lat_ms:.2f} ms ({std_fps:.1f} FPS)")
            print(f"CLAHE Enhancement + Inference Latency : {clahe_lat_ms:.2f} ms ({clahe_fps:.1f} FPS)")
            print(f"CLAHE Processing Overhead            : +{clahe_lat_ms - std_lat_ms:.2f} ms per frame")
            print("=" * 96)

            results["detector_benchmarks"] = {
                "standard_latency_ms": round(std_lat_ms, 2),
                "standard_fps": round(std_fps, 1),
                "clahe_latency_ms": round(clahe_lat_ms, 2),
                "clahe_fps": round(clahe_fps, 1),
                "clahe_overhead_ms": round(clahe_lat_ms - std_lat_ms, 2),
            }

    return results


if __name__ == "__main__":
    run_benchmark()
