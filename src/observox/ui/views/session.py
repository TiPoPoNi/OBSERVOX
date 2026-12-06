"""Workspace 2: Live / Recorded Session View Controller."""

from __future__ import annotations

import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
import pandas as pd
import streamlit as st

from observox.config.settings import AppConfig, get_config
from observox.core.schemas.session import SessionStatus
from observox.core.schemas.vision import FaceBoundingBox, RawDetection
from observox.database.repository import DatabaseManager
from observox.services.processing_service import ProcessingService
from observox.services.session_service import SessionService
from observox.ui.styles.design_system import (
    COLOR_BORDER_SUBTLE,
    COLOR_PRIMARY,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_PRIMARY,
    STATUS_COLORS,
    render_alert_box,
    render_empty_state,
    render_metric_card,
    render_section_heading,
    render_status_badge,
)
from observox.utils.security import sanitize_filename, validate_file_magic_bytes, validate_file_size
from observox.vision.capture import VideoSource, annotate_frame
from observox.vision.detector import FaceDetectorWrapper
from observox.vision.tracker import AnonymousFaceTracker


def render_session_section(
    db: DatabaseManager,
    config: AppConfig,
) -> None:
    """Wrapper entry point for the live session workspace."""
    session_service = SessionService(db)
    processing_service = ProcessingService(db, config)
    render_live_recorded_session(db, session_service, processing_service)


def render_live_recorded_session(
    db: DatabaseManager,
    session_service: SessionService,
    processing_service: ProcessingService,
) -> None:
    """Render camera, audio input, and live session processing controls."""
    config: AppConfig = processing_service.config

    render_section_heading(
        title="Live Session Workspace",
        subtitle="Manage live camera feeds, upload recorded classroom media, and oversee real-time anonymous presence telemetry.",
        badge_text="Ephemeral Processing",
        badge_status="neutral",
    )

    # Initialize tracker and detector in session state
    if "tracker" not in st.session_state:
        st.session_state.tracker = AnonymousFaceTracker(
            iou_threshold=config.vision.track_iou_threshold,
            max_inactive_frames=config.vision.track_max_inactive_frames,
        )
    if "detector" not in st.session_state:
        model_path = config.storage.face_model_path
        if model_path.exists():
            try:
                st.session_state.detector = FaceDetectorWrapper(
                    model_path=model_path,
                    min_detection_confidence=config.vision.min_detection_confidence,
                )
            except Exception as e:
                st.error(f"Error loading MediaPipe FaceDetector: {e}")
                st.session_state.detector = None
        else:
            st.session_state.detector = None

    # State tracking
    if "session_active" not in st.session_state:
        st.session_state.session_active = False
    if "session_paused" not in st.session_state:
        st.session_state.session_paused = False
    if "current_session_id" not in st.session_state:
        st.session_state.current_session_id = None
    if "session_start_time" not in st.session_state:
        st.session_state.session_start_time = None
    if "session_accumulated_seconds" not in st.session_state:
        st.session_state.session_accumulated_seconds = 0.0
    if "live_track_events" not in st.session_state:
        st.session_state.live_track_events = {}
    if "live_raw_tracking_records" not in st.session_state:
        st.session_state.live_raw_tracking_records = []

    # 1. Real-Time Telemetry Bar
    is_active = st.session_state.session_active
    is_paused = st.session_state.session_paused
    current_sid = st.session_state.current_session_id or "—"

    # Compute accurate elapsed time
    if is_active and not is_paused and st.session_state.session_start_time:
        elapsed_sec = int(time.time() - st.session_state.session_start_time + st.session_state.session_accumulated_seconds)
    else:
        elapsed_sec = int(st.session_state.session_accumulated_seconds)

    mins, secs = divmod(elapsed_sec, 60)
    hours, mins = divmod(mins, 60)
    timer_str = f"{hours:02d}:{mins:02d}:{secs:02d}"

    status_str = "ACTIVE" if (is_active and not is_paused) else ("PAUSED" if is_paused else "IDLE")
    status_kind = "danger" if (is_active and not is_paused) else ("warning" if is_paused else "neutral")

    # Render Telemetry Metrics
    kpi_cols = st.columns(5)
    with kpi_cols[0]:
        st.metric(label="Session State", value=status_str, delta="Processing" if is_active else "Standby")
    with kpi_cols[1]:
        st.metric(label="Session Timer", value=timer_str, delta="Elapsed")
    with kpi_cols[2]:
        active_tracks_cnt = len(st.session_state.live_track_events)
        st.metric(label="Detected Tracks", value=active_tracks_cnt, delta="Anonymous IDs")
    with kpi_cols[3]:
        st.metric(label="Video Engine", value="640x480 @ 15fps", delta="Local MediaPipe")
    with kpi_cols[4]:
        st.metric(label="Acoustic Engine", value="16 kHz PCM", delta="Local VAD/RMS")

    st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)

    # 2. Session Configuration & Control Deck
    with st.container():
        st.markdown(
            f"""
            <div style="background-color: #ffffff; border: 1px solid {COLOR_BORDER_SUBTLE};
                        border-radius: 8px; padding: 1.1rem 1.3rem; margin-bottom: 1.2rem;">
                <div style="font-size: 0.88rem; font-weight: 700; color: {COLOR_TEXT_PRIMARY}; margin-bottom: 0.6rem;">
                    Session Controller & Participant Consent
                </div>
            """,
            unsafe_allow_html=True,
        )

        col_cfg, col_ctrl = st.columns([3, 2])

        with col_cfg:
            session_title = st.text_input(
                "Classroom Session Title:",
                value=st.session_state.get("session_title", "Lecture: Multimodal Data Systems"),
                key="input_session_title",
                disabled=is_active,
            )
            st.session_state["session_title"] = session_title

            consent_confirmed = st.checkbox(
                "📋 I confirm participants have been notified and consented to anonymous observational attendance recording.",
                value=st.session_state.get("classroom_consent_confirmed", False),
                key="chk_classroom_consent",
                disabled=is_active,
            )
            st.session_state["classroom_consent_confirmed"] = consent_confirmed

        with col_ctrl:
            st.write("")
            st.write("")
            if not is_active:
                if st.button("▶ Start New Session", type="primary", use_container_width=True):
                    if not consent_confirmed:
                        st.error("Explicit participant notification and privacy consent is required before recording.")
                    else:
                        new_sid = session_service.start_session(session_title)
                        st.session_state.current_session_id = new_sid
                        st.session_state.session_start_time = time.time()
                        st.session_state.session_accumulated_seconds = 0.0
                        st.session_state.session_active = True
                        st.session_state.session_paused = False
                        st.session_state.live_track_events = {}
                        st.session_state.live_raw_tracking_records = []
                        st.success(f"Started session `{new_sid}`")
                        st.rerun()
            else:
                c_pause, c_stop = st.columns(2)
                with c_pause:
                    if not is_paused:
                        if st.button("⏸ Pause Session", use_container_width=True):
                            # Accumulate elapsed time and pause
                            now = time.time()
                            start_t = st.session_state.session_start_time or now
                            st.session_state.session_accumulated_seconds += (now - start_t)
                            st.session_state.session_paused = True
                            st.session_state.session_start_time = None
                            st.info("Session paused.")
                            st.rerun()
                    else:
                        if st.button("▶ Resume Session", type="primary", use_container_width=True):
                            st.session_state.session_start_time = time.time()
                            st.session_state.session_paused = False
                            st.success("Session resumed.")
                            st.rerun()

                with c_stop:
                    # Finalize confirmation expander to avoid accidental termination
                    with st.popover("⏹ Finalize Session", use_container_width=True):
                        st.warning("Finalizing will conclude observation, compute multimodal attendance, and persist timeline scores.")
                        if st.button("Confirm Finalization", type="primary", use_container_width=True):
                            # Calculate total elapsed seconds
                            total_elapsed = st.session_state.session_accumulated_seconds
                            if st.session_state.session_start_time and not is_paused:
                                total_elapsed += (time.time() - st.session_state.session_start_time)
                            total_elapsed = max(1.0, total_elapsed)

                            sid = st.session_state.current_session_id

                            # 1. Finalize attendance via SessionService
                            summary = session_service.finalize_session(
                                session_id=sid,
                                title=session_title,
                                elapsed_seconds=total_elapsed,
                                track_events=st.session_state.live_track_events,
                                attendance_engine=processing_service.attendance_engine,
                            )

                            # 2. Record raw tracking events batch
                            if st.session_state.live_raw_tracking_records:
                                db.record_tracking_events_batch(st.session_state.live_raw_tracking_records)

                            # 3. Synchronize multimodal timeline and generate recommendations
                            raw_events = db.get_tracking_events(sid)
                            audio_metrics = db.get_audio_metrics(sid)

                            processing_service.process_and_persist_multimodal_timeline(
                                session_id=sid,
                                duration_seconds=total_elapsed,
                                tracking_events=raw_events,
                                audio_metrics=audio_metrics,
                            )

                            st.session_state.session_active = False
                            st.session_state.session_paused = False
                            st.session_state.session_accumulated_seconds = 0.0
                            st.session_state.session_start_time = None
                            st.success(f"Finalized session `{sid}` ({int(total_elapsed)}s duration, {len(summary.records)} attendees).")
                            st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

    # 3. Media Ingestion Stream Selection
    input_method = st.radio(
        "Choose Video Processing Source:",
        options=["Synthetic Classroom Simulation", "Upload Video File", "Live Webcam"],
        horizontal=True,
    )

    col_view, col_metrics = st.columns([3, 2])

    if input_method == "Synthetic Classroom Simulation":
        with col_view:
            st.markdown("##### Simulated Multi-Participant Stream")
            st.caption("Demonstrates tracking logic, IoU re-association, and temporary disappearance recovery.")
            sim_steps = st.slider("Simulation Frame Steps", min_value=5, max_value=30, value=12, step=1)
            run_sim = st.button("▶ Run Simulation Sequence", type="primary", use_container_width=True)
            img_placeholder = st.empty()

        with col_metrics:
            st.markdown("##### Real-Time Anonymous Telemetry")
            telemetry_placeholder = st.empty()

        if run_sim:
            tracker: AnonymousFaceTracker = st.session_state.tracker
            tracker.reset()

            for step in range(1, sim_steps + 1):
                timestamp = step * 0.5
                frame = np.ones((480, 640, 3), dtype=np.uint8) * 240
                cv2.rectangle(frame, (60, 20), (580, 90), (35, 55, 45), -1)
                cv2.putText(frame, "CLASSROOM SIMULATION", (170, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 240, 200), 2)

                dets = []
                # Participant 1 (Alice): smooth sine motion
                x1 = 120 + int(np.sin(step * 0.5) * 12)
                y1 = 180 + int(np.cos(step * 0.5) * 6)
                cv2.circle(frame, (x1 + 45, y1 + 55), 45, (180, 150, 120), -1)
                dets.append(RawDetection(FaceBoundingBox(x1, y1, 90, 110), 0.94, timestamp))

                # Participant 2 (Bob): center desk
                x2 = 280 + (step % 2) * 2
                y2 = 190
                cv2.circle(frame, (x2 + 45, y2 + 55), 45, (160, 150, 130), -1)
                dets.append(RawDetection(FaceBoundingBox(x2, y2, 90, 110), 0.91, timestamp))

                # Participant 3 (Charlie): occluded/disappeared on steps 4, 5, 6
                if step not in (4, 5, 6):
                    x3 = 450 + int(np.cos(step * 0.4) * 8)
                    y3 = 185
                    cv2.circle(frame, (x3 + 45, y3 + 55), 45, (190, 140, 140), -1)
                    dets.append(RawDetection(FaceBoundingBox(x3, y3, 90, 110), 0.88, timestamp))

                result = tracker.update(dets, timestamp=timestamp)
                annotated = annotate_frame(frame, result, low_light=False, show_confidence=True)
                img_placeholder.image(annotated, channels="BGR", use_container_width=True)

                if st.session_state.session_active:
                    sid = st.session_state.current_session_id
                    for t in result.active_tracks:
                        tid = t.track_id
                        if tid not in st.session_state.live_track_events:
                            st.session_state.live_track_events[tid] = []
                        st.session_state.live_track_events[tid].append(timestamp)
                        st.session_state.live_raw_tracking_records.append(
                            {
                                "session_id": sid,
                                "track_id": tid,
                                "timestamp": timestamp,
                                "bbox_x": t.bbox.x,
                                "bbox_y": t.bbox.y,
                                "bbox_w": t.bbox.w,
                                "bbox_h": t.bbox.h,
                                "confidence": t.confidence,
                                "status": t.status,
                            }
                        )

                track_rows = [
                    {
                        "Track ID": f"#{t.track_id}",
                        "Status": t.status.capitalize(),
                        "Confidence": f"{int(t.confidence * 100)}%",
                        "Detections": t.total_detections,
                        "Movement": f"{t.movement_distance:.1f} px",
                    }
                    for t in result.all_tracks
                ]
                if track_rows:
                    telemetry_placeholder.dataframe(pd.DataFrame(track_rows), use_container_width=True, hide_index=True)

                time.sleep(0.06)

            st.success(f"Simulation completed ({sim_steps} frames evaluated).")

    elif input_method == "Upload Video File":
        uploaded_video = st.file_uploader("Upload Classroom Video (MP4, AVI, MOV)", type=["mp4", "avi", "mov"])
        with col_view:
            video_placeholder = st.empty()
        with col_metrics:
            video_telemetry = st.empty()

        if uploaded_video:
            try:
                clean_name = sanitize_filename(uploaded_video.name)
                suffix = Path(clean_name).suffix.lower()
                if suffix not in config.security.allowed_video_extensions:
                    st.error(f"Unsupported format '{suffix}'. Allowed: {config.security.allowed_video_extensions}")
                    return

                video_bytes = uploaded_video.read()
                validate_file_size(len(video_bytes), config.security.max_upload_size_mb * 1024 * 1024)
                validate_file_magic_bytes(video_bytes[:64], suffix)
            except Exception as e:
                st.error(f"Security validation failed: {e}")
                return

            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_file:
                tmp_file.write(video_bytes)
                temp_path = tmp_file.name

            try:
                with VideoSource(temp_path) as vsource:
                    if vsource.is_opened():
                        props = vsource.get_properties()
                        total_frames = props.get("total_frames", props.get("frame_count", 0))
                        fps = props.get("fps", 15.0)

                        st.info(f"Loaded: `{clean_name}` ({props['width']}x{props['height']} @ {fps:.1f} FPS, {total_frames} frames)")

                        max_budget = min(120, total_frames) if total_frames > 10 else 30
                        max_frames = st.slider("Process Frame Budget", min_value=5, max_value=max(10, max_budget), value=min(30, max_budget))

                        if st.button("▶ Process Uploaded Video Frames", type="primary", use_container_width=True):
                            tracker = AnonymousFaceTracker()
                            detector = st.session_state.detector

                            if detector is None:
                                st.error("FaceDetectorWrapper not initialized. Ensure local model exists.")
                            else:
                                frame_idx = 0
                                sid = st.session_state.current_session_id or f"sess-video-{int(time.time())}"

                                with st.spinner("Extracting and analyzing audio track from video..."):
                                    processing_service.extract_and_analyze_video_audio(sid, temp_path)

                                while frame_idx < max_frames:
                                    ret, frame = vsource.read_frame()
                                    if not ret or frame is None:
                                        break
                                    frame_idx += 1
                                    ts = frame_idx / (fps if fps > 0 else 15.0)

                                    detections, meta = detector.detect_faces(frame, timestamp=ts)
                                    result = tracker.update(detections, timestamp=ts)

                                    annotated = annotate_frame(frame, result, low_light=meta.get("low_light", False), show_confidence=True)
                                    video_placeholder.image(annotated, channels="BGR", use_container_width=True)

                                    if st.session_state.session_active:
                                        for t in result.active_tracks:
                                            tid = t.track_id
                                            if tid not in st.session_state.live_track_events:
                                                st.session_state.live_track_events[tid] = []
                                            st.session_state.live_track_events[tid].append(ts)
                                            st.session_state.live_raw_tracking_records.append(
                                                {
                                                    "session_id": sid,
                                                    "track_id": tid,
                                                    "timestamp": ts,
                                                    "bbox_x": t.bbox.x,
                                                    "bbox_y": t.bbox.y,
                                                    "bbox_w": t.bbox.w,
                                                    "bbox_h": t.bbox.h,
                                                    "confidence": t.confidence,
                                                    "status": t.status,
                                                }
                                            )

                                    track_rows = [
                                        {
                                            "Track ID": f"#{t.track_id}",
                                            "Status": t.status.capitalize(),
                                            "Confidence": f"{int(t.confidence * 100)}%",
                                            "Detections": t.total_detections,
                                        }
                                        for t in result.all_tracks
                                    ]
                                    if track_rows:
                                        video_telemetry.dataframe(pd.DataFrame(track_rows), use_container_width=True, hide_index=True)

                                st.success(f"Processed {frame_idx} video frames successfully.")
                    else:
                        st.error("Could not open video file.")
            finally:
                Path(temp_path).unlink(missing_ok=True)

    elif input_method == "Live Webcam":
        cam_idx = st.number_input("Camera Index", min_value=0, max_value=5, value=0)
        with col_view:
            cam_placeholder = st.empty()
            enable_cam = st.toggle("Activate Webcam Feed", value=False)
        with col_metrics:
            cam_telemetry = st.empty()

        if enable_cam:
            with VideoSource(source=int(cam_idx)) as source:
                if not source.is_opened():
                    st.warning(f"Could not connect to camera index {cam_idx}. Verify device connection and permissions.")
                else:
                    detector = st.session_state.detector
                    tracker = st.session_state.tracker
                    frame_count = 0
                    start_epoch = time.time()

                    while frame_count < 40:
                        ret, frame = source.read_frame()
                        if not ret or frame is None:
                            break
                        frame_count += 1
                        ts = time.time() - start_epoch

                        if detector:
                            detections, meta = detector.detect_faces(frame, timestamp=ts)
                            result = tracker.update(detections, timestamp=ts)
                            annotated = annotate_frame(frame, result, low_light=meta.get("low_light", False), show_confidence=True)

                            if st.session_state.session_active:
                                sid = st.session_state.current_session_id
                                for t in result.active_tracks:
                                    tid = t.track_id
                                    if tid not in st.session_state.live_track_events:
                                        st.session_state.live_track_events[tid] = []
                                    st.session_state.live_track_events[tid].append(ts)
                                    st.session_state.live_raw_tracking_records.append(
                                        {
                                            "session_id": sid,
                                            "track_id": tid,
                                            "timestamp": ts,
                                            "bbox_x": t.bbox.x,
                                            "bbox_y": t.bbox.y,
                                            "bbox_w": t.bbox.w,
                                            "bbox_h": t.bbox.h,
                                            "confidence": t.confidence,
                                            "status": t.status,
                                        }
                                    )
                        else:
                            annotated = frame

                        cam_placeholder.image(annotated, channels="BGR", use_container_width=True)
                        time.sleep(0.04)
