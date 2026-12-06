"""Multimodal signal synchronization and temporal alignment module.

Aligns asynchronous visual tracking events and acoustic metrics into discrete,
unified time windows across a classroom session. Handles clock offset compensation,
clock drift, late-arriving packets, and missing modalities.
"""

from __future__ import annotations

import collections
import math
from typing import Any, Deque, Dict, List, Optional, Tuple
import numpy as np

from observox.config.logging_config import get_logger
from observox.core.schemas.fusion import ModalityFeatureContract, SynchronizedWindow

logger = get_logger("observox.fusion.synchronizer")


class MultimodalSynchronizer:
    """Aligns video detection events and audio metrics on a unified timeline."""

    def __init__(
        self,
        window_duration_seconds: float = 5.0,
        hop_duration_seconds: Optional[float] = None,
        movement_scale_px: float = 40.0,
        clock_offset_seconds: float = 0.0,
        clock_drift_ppm: float = 0.0,
        auto_align: bool = False,
    ) -> None:
        """Initialize synchronizer.

        Args:
            window_duration_seconds: Time interval for each synchronization slice.
            hop_duration_seconds: Step between consecutive windows. Defaults to window_duration_seconds.
            movement_scale_px: Movement reference in pixels corresponding to movement_level 1.0.
            clock_offset_seconds: Audio-to-video clock offset in seconds (t_aligned = t_audio + offset).
            clock_drift_ppm: Clock drift compensation in parts-per-million.
            auto_align: If True, automatically estimates clock offset from first timestamps.
        """
        self.window_duration = max(0.5, float(window_duration_seconds))
        self.hop_duration = max(0.2, float(hop_duration_seconds)) if hop_duration_seconds else self.window_duration
        self.movement_scale = max(1.0, float(movement_scale_px))
        self.clock_offset = float(clock_offset_seconds)
        self.clock_drift_factor = 1.0 + (float(clock_drift_ppm) / 1_000_000.0)
        self.auto_align = auto_align

    def estimate_clock_offset(
        self,
        tracking_events: List[Dict[str, Any]],
        audio_metrics: List[Dict[str, Any]],
    ) -> float:
        """Estimate the initial clock offset between audio and video streams.

        Args:
            tracking_events: List of raw tracking events with timestamps.
            audio_metrics: List of audio metric dictionaries.

        Returns:
            float: Estimated clock offset in seconds (t_video_start - t_audio_start).
        """
        if not tracking_events or not audio_metrics:
            return 0.0

        v_min = min(float(ev.get("timestamp", 0.0)) for ev in tracking_events)
        a_min = min(float(a.get("window_start", 0.0)) for a in audio_metrics)

        # Difference represents clock offset
        return round(v_min - a_min, 4)

    def synchronize_streams(
        self,
        session_duration_seconds: float,
        tracking_events: List[Dict[str, Any]],
        audio_metrics: List[Dict[str, Any]],
        start_offset: float = 0.0,
        clock_offset_seconds: Optional[float] = None,
    ) -> List[SynchronizedWindow]:
        """Synchronize video tracking events and audio metrics into contiguous time windows.

        Handles non-zero timestamp origins, clock offsets, drift, out-of-order events,
        and missing modalities cleanly.

        Args:
            session_duration_seconds: Total duration of observation session in seconds.
            tracking_events: List of tracking event dictionaries.
            audio_metrics: List of window audio metric dictionaries.
            start_offset: Global start timestamp offset in seconds.
            clock_offset_seconds: Specific audio clock offset override.

        Returns:
            List[SynchronizedWindow]: Chronological sequence of synchronized window objects.
        """
        # Determine effective clock offset
        effective_offset = self.clock_offset
        if clock_offset_seconds is not None:
            effective_offset = float(clock_offset_seconds)
        elif self.auto_align and tracking_events and audio_metrics:
            effective_offset = self.estimate_clock_offset(tracking_events, audio_metrics)

        # 1. Sort and normalize tracking events (handle late-arriving / out-of-order)
        sorted_events: List[Dict[str, Any]] = sorted(
            tracking_events,
            key=lambda x: float(x.get("timestamp", 0.0)),
        )

        # 2. Sort and apply clock alignment to audio metrics
        aligned_audio: List[Dict[str, Any]] = []
        for a in audio_metrics:
            a_copy = dict(a)
            raw_start = float(a.get("window_start", 0.0))
            raw_end = float(a.get("window_end", 0.0))
            # Apply offset and drift correction
            a_copy["window_start"] = (raw_start * self.clock_drift_factor) + effective_offset
            a_copy["window_end"] = (raw_end * self.clock_drift_factor) + effective_offset
            aligned_audio.append(a_copy)

        aligned_audio.sort(key=lambda x: float(x["window_start"]))

        # Determine session duration (session_duration_seconds is the authoritative boundary)
        effective_duration = max(self.window_duration, session_duration_seconds)

        # Calculate window boundary steps
        total_steps = int(math.ceil(max(0.0, effective_duration - start_offset) / self.hop_duration))
        if total_steps <= 0:
            total_steps = 1

        windows: List[SynchronizedWindow] = []

        for idx in range(total_steps):
            w_start = start_offset + (idx * self.hop_duration)
            w_end = w_start + self.window_duration

            # Stop if window starts beyond session duration and we have at least 1 window
            if w_start >= effective_duration and len(windows) > 0:
                break

            quality_alerts: List[str] = []
            feature_contracts: List[ModalityFeatureContract] = []

            # ----------------------------------------------------
            # 1. Visual Feature Aggregation
            # ----------------------------------------------------
            win_events = [
                ev for ev in sorted_events
                if w_start <= float(ev.get("timestamp", 0.0)) < w_end
            ]

            has_vision = len(win_events) > 0
            face_count = 0.0
            vis_presence = 0.0
            movement_px = 0.0
            mean_conf = 0.0
            frame_cnt = 0
            track_continuity = 1.0
            visual_quality = 1.0

            if has_vision:
                frames_in_win: Dict[float, List[Dict[str, Any]]] = {}
                for ev in win_events:
                    frames_in_win.setdefault(float(ev["timestamp"]), []).append(ev)

                frame_cnt = len(frames_in_win)
                face_counts = [len(evs) for evs in frames_in_win.values()]
                face_count = float(np.mean(face_counts)) if face_counts else 0.0

                vis_presence = 1.0 if face_count >= 1.0 else (face_count / 1.0)
                vis_presence = min(1.0, max(0.0, vis_presence))

                # Trajectory and track continuity analysis
                tracks_positions: Dict[int, List[Tuple[float, float]]] = {}
                track_ids_in_win = set()

                for ev in win_events:
                    tid = int(ev.get("track_id", 1))
                    track_ids_in_win.add(tid)
                    cx = float(ev.get("bbox_x", 0.0)) + float(ev.get("bbox_w", 0.0)) / 2.0
                    cy = float(ev.get("bbox_y", 0.0)) + float(ev.get("bbox_h", 0.0)) / 2.0
                    tracks_positions.setdefault(tid, []).append((cx, cy))

                total_dist = 0.0
                for pts in tracks_positions.values():
                    for i in range(1, len(pts)):
                        dx = pts[i][0] - pts[i - 1][0]
                        dy = pts[i][1] - pts[i - 1][1]
                        total_dist += math.sqrt(dx * dx + dy * dy)

                movement_px = total_dist
                confidences = [
                    float(ev.get("confidence", 0.0))
                    for ev in win_events
                    if "confidence" in ev
                ]
                mean_conf = float(np.mean(confidences)) if confidences else 0.80

                # Track continuity: ratio of active frames per track
                if track_ids_in_win and frame_cnt > 0:
                    avg_track_len = len(win_events) / (len(track_ids_in_win) * frame_cnt)
                    track_continuity = min(1.0, max(0.0, avg_track_len))

                if mean_conf < 0.60:
                    quality_alerts.append("low_visual_confidence")
                    visual_quality = max(0.3, mean_conf)
                else:
                    visual_quality = min(1.0, mean_conf)

            norm_movement = min(1.0, max(0.0, movement_px / self.movement_scale))

            # Record Vision Contracts
            if has_vision:
                feature_contracts.append(
                    ModalityFeatureContract(
                        modality="vision",
                        name="visual_presence",
                        timestamp=(w_start + w_end) / 2.0,
                        window_start=w_start,
                        window_end=w_end,
                        value=vis_presence,
                        confidence=mean_conf,
                        is_valid=True,
                    )
                )
                feature_contracts.append(
                    ModalityFeatureContract(
                        modality="motion",
                        name="movement_level",
                        timestamp=(w_start + w_end) / 2.0,
                        window_start=w_start,
                        window_end=w_end,
                        value=norm_movement,
                        confidence=mean_conf,
                        is_valid=True,
                    )
                )

            # ----------------------------------------------------
            # 2. Audio Feature Aggregation
            # ----------------------------------------------------
            overlapping_audio = [
                a for a in aligned_audio
                if (float(a.get("window_start", 0.0)) < w_end and float(a.get("window_end", 0.0)) > w_start)
            ]

            has_audio = len(overlapping_audio) > 0
            rms = 0.0
            zcr = 0.0
            activity_ratio = 0.0
            silence_ratio = 0.0
            noise_level = "low"
            snr_db = 20.0
            clipping_ratio = 0.0
            vad_conf = 1.0

            if has_audio:
                rms_list = [float(a.get("rms_energy", 0.0)) for a in overlapping_audio]
                zcr_list = [float(a.get("zero_crossing_rate", 0.0)) for a in overlapping_audio]
                active_list = [1.0 if a.get("activity_detected", False) else 0.0 for a in overlapping_audio]
                silence_list = [1.0 if a.get("is_silence", False) else 0.0 for a in overlapping_audio]

                rms = float(np.mean(rms_list))
                zcr = float(np.mean(zcr_list))
                activity_ratio = float(np.mean(active_list))
                silence_ratio = float(np.mean(silence_list))

                noise_counts: Dict[str, int] = {}
                for a in overlapping_audio:
                    lvl = a.get("noise_level", "low")
                    noise_counts[lvl] = noise_counts.get(lvl, 0) + 1
                noise_level = max(noise_counts.items(), key=lambda x: x[1])[0]

                # Acoustic quality metrics if available
                snr_vals = [float(a["snr_db"]) for a in overlapping_audio if "snr_db" in a]
                if snr_vals:
                    snr_db = float(np.mean(snr_vals))

                clip_vals = [float(a["clipping_ratio"]) for a in overlapping_audio if "clipping_ratio" in a]
                if clip_vals:
                    clipping_ratio = float(np.mean(clip_vals))

                vad_vals = [float(a["vad_confidence"]) for a in overlapping_audio if "vad_confidence" in a]
                if vad_vals:
                    vad_conf = float(np.mean(vad_vals))

                # Check audio alerts
                if noise_level in ("high", "moderate") or snr_db < 10.0:
                    quality_alerts.append("high_audio_noise")
                if clipping_ratio > 0.01:
                    quality_alerts.append("audio_clipping_detected")

                # Record Audio Contracts
                feature_contracts.append(
                    ModalityFeatureContract(
                        modality="audio",
                        name="audio_activity",
                        timestamp=(w_start + w_end) / 2.0,
                        window_start=w_start,
                        window_end=w_end,
                        value=activity_ratio,
                        confidence=vad_conf,
                        is_valid=True,
                    )
                )
                feature_contracts.append(
                    ModalityFeatureContract(
                        modality="audio",
                        name="rms_energy",
                        timestamp=(w_start + w_end) / 2.0,
                        window_start=w_start,
                        window_end=w_end,
                        value=rms,
                        confidence=vad_conf,
                        is_valid=True,
                    )
                )

            # Construct window instance
            win = SynchronizedWindow(
                window_index=idx + 1,
                window_start=w_start,
                window_end=w_end,
                has_visual_data=has_vision,
                face_count=face_count,
                visual_presence_ratio=vis_presence,
                movement_distance=movement_px,
                movement_level=norm_movement,
                mean_detection_confidence=mean_conf,
                frame_count=frame_cnt,
                has_audio_data=has_audio,
                rms_energy=rms,
                zero_crossing_rate=zcr,
                audio_activity_ratio=activity_ratio,
                silence_ratio=silence_ratio,
                noise_level=noise_level,
                clock_offset=effective_offset,
                track_continuity=track_continuity,
                visual_quality_score=visual_quality,
                audio_snr_db=snr_db,
                audio_clipping_ratio=clipping_ratio,
                vad_speech_confidence=vad_conf,
                quality_alerts=quality_alerts,
                feature_contracts=feature_contracts,
            )
            windows.append(win)

        return windows


class MultimodalStreamBuffer:
    """Sliding temporal window buffer for online/streaming multimodal synchronization."""

    def __init__(
        self,
        synchronizer: Optional[MultimodalSynchronizer] = None,
        grace_period_seconds: float = 0.5,
    ) -> None:
        """Initialize streaming buffer.

        Args:
            synchronizer: MultimodalSynchronizer instance (default: 5.0s window).
            grace_period_seconds: Lateness grace period before finalizing a window.
        """
        self.synchronizer = synchronizer or MultimodalSynchronizer()
        self.grace_period = max(0.1, float(grace_period_seconds))
        self._video_buffer: List[Dict[str, Any]] = []
        self._audio_buffer: List[Dict[str, Any]] = []
        self._next_window_index: int = 1
        self._last_emitted_timestamp: float = 0.0

    def push_video_event(self, event: Dict[str, Any]) -> None:
        """Push a video tracking event into the buffer."""
        self._video_buffer.append(dict(event))

    def push_audio_metric(self, metric: Dict[str, Any]) -> None:
        """Push an audio metric dictionary into the buffer."""
        self._audio_buffer.append(dict(metric))

    def pop_ready_windows(self, current_time: float) -> List[SynchronizedWindow]:
        """Pop and return all windows whose end timestamp is older than current_time - grace_period."""
        ready_windows: List[SynchronizedWindow] = []
        win_dur = self.synchronizer.window_duration

        while (self._last_emitted_timestamp + win_dur + self.grace_period) <= current_time:
            w_start = self._last_emitted_timestamp
            w_end = w_start + win_dur

            windows = self.synchronizer.synchronize_streams(
                session_duration_seconds=w_end,
                tracking_events=self._video_buffer,
                audio_metrics=self._audio_buffer,
                start_offset=w_start,
            )

            if windows:
                ready_win = windows[0]
                ready_win.window_index = self._next_window_index
                self._next_window_index += 1
                ready_windows.append(ready_win)

            self._last_emitted_timestamp = w_end

            # Evict obsolete data from buffer
            cutoff = w_start - win_dur
            self._video_buffer = [
                ev for ev in self._video_buffer
                if float(ev.get("timestamp", 0.0)) >= cutoff
            ]
            self._audio_buffer = [
                a for a in self._audio_buffer
                if float(a.get("window_end", 0.0)) >= cutoff
            ]

        return ready_windows

    def flush_all(self, session_duration: Optional[float] = None) -> List[SynchronizedWindow]:
        """Flush all remaining buffered data into synchronized windows."""
        max_v = max([float(ev.get("timestamp", 0.0)) for ev in self._video_buffer], default=0.0)
        max_a = max([float(a.get("window_end", 0.0)) for a in self._audio_buffer], default=0.0)
        dur = session_duration or max(max_v, max_a, self._last_emitted_timestamp + self.synchronizer.window_duration)

        if dur <= self._last_emitted_timestamp:
            return []

        remaining = self.synchronizer.synchronize_streams(
            session_duration_seconds=dur,
            tracking_events=self._video_buffer,
            audio_metrics=self._audio_buffer,
            start_offset=self._last_emitted_timestamp,
        )

        for w in remaining:
            w.window_index = self._next_window_index
            self._next_window_index += 1

        self._video_buffer.clear()
        self._audio_buffer.clear()
        return remaining
