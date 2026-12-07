"""Workspace 2: Session Studio (Live, Recorded Media, Audio & Synthetic Simulation)."""

from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
import pandas as pd
import streamlit as st

from observox.audio.analyzer import AudioAnalyzer
from observox.audio.capture import AudioSourceLoader, MicrophoneCapture
from observox.config.settings import AppConfig
from observox.core.schemas.session import SessionStatus
from observox.core.schemas.vision import FaceBoundingBox, RawDetection
from observox.database.repository import DatabaseManager
from observox.privacy.controls import enforce_sensor_consent
from observox.services.processing_service import ProcessingService
from observox.services.session_service import SessionService
from observox.ui.styles.design_system import (
    get_theme_tokens,
    render_alert_box,
    render_section_heading,
)
from observox.utils.security import SafeTemporaryFile, sanitize_filename, save_uploaded_file_chunked
from observox.vision.capture import VideoSource, annotate_frame
from observox.vision.confidence import evaluate_frame_blur, evaluate_lighting_detailed
from observox.vision.detector import FaceDetectorWrapper
from observox.vision.tracker import AnonymousFaceTracker


def _get_or_init_detector(config: AppConfig) -> Optional[FaceDetectorWrapper]:
    """Lazy-initialize the offline MediaPipe FaceDetectorWrapper only when capture runs."""
    if st.session_state.get("detector") is not None:
        return st.session_state.detector
    model_path = config.storage.face_model_path
    if not model_path.exists():
        st.session_state.detector = None
        return None
    try:
        st.session_state.detector = FaceDetectorWrapper(
            model_path=model_path,
            min_detection_confidence=config.vision.min_detection_confidence,
            allow_network_download=False,
        )
    except Exception as exc:
        st.warning(f"MediaPipe FaceDetector unavailable: {exc}")
        st.session_state.detector = None
    return st.session_state.detector


def render_session_section(
    db: DatabaseManager,
    config: AppConfig,
) -> None:
    """Wrapper entry point for Session Studio workspace."""
    session_service = SessionService(db)
    processing_service = ProcessingService(db, config)
    render_live_recorded_session(db, session_service, processing_service)


def render_live_recorded_session(
    db: DatabaseManager,
    session_service: SessionService,
    processing_service: ProcessingService,
) -> None:
    """Render Session Studio: configuration, lifecycle controls, capture sources, and quality meters."""
    config: AppConfig = processing_service.config
    t = get_theme_tokens()

    render_section_heading(
        title="Session Studio",
        subtitle="Configure classroom sessions, control observation lifecycle, and ingest synthetic, uploaded, or local sensor feeds.",
        badge_text="Demo Mode Only" if config.demo_mode else "Consent-Gated Local",
        badge_status="warning" if config.demo_mode else "info",
    )

    if config.demo_mode:
        render_alert_box(
            title="Public Demo Mode Active (OBSERVOX_DEMO_MODE=true)",
            message="Physical camera and microphone hardware capture are disabled on public demo deployments. "
            "Use the Synthetic Classroom Simulation below or deploy locally for live camera/microphone observation.",
            level="info",
            icon="🧪",
        )

    # Initialize lightweight tracker state lazily (MediaPipe detector deferred until capture)
    if "tracker" not in st.session_state:
        st.session_state.tracker = AnonymousFaceTracker(
            iou_threshold=config.vision.track_iou_threshold,
            max_inactive_frames=config.vision.track_max_inactive_frames,
        )
    if "detector" not in st.session_state:
        st.session_state.detector = None

    defaults = {
        "session_active": False,
        "session_paused": False,
        "current_session_id": None,
        "session_start_time": None,
        "session_accumulated_seconds": 0.0,
        "live_track_events": {},
        "live_raw_tracking_records": [],
        "studio_last_quality": {"lighting": "—", "blur": "—", "audio_status": "No audio processed yet"},
        "studio_completed_sid": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

    is_active: bool = st.session_state.session_active
    is_paused: bool = st.session_state.session_paused

    # Calculate elapsed timer & session progress
    if is_active and not is_paused and st.session_state.session_start_time:
        elapsed_sec = float(
            time.time() - st.session_state.session_start_time + st.session_state.session_accumulated_seconds
        )
    else:
        elapsed_sec = float(st.session_state.session_accumulated_seconds)

    mins, secs = divmod(int(elapsed_sec), 60)
    hours, mins = divmod(mins, 60)
    timer_str = f"{hours:02d}:{mins:02d}:{secs:02d}"
    status_str = "ACTIVE" if (is_active and not is_paused) else ("PAUSED" if is_paused else "READY")

    # 1. Live Telemetry Cards
    m1, m2, m3, m4, m5 = st.columns(5)
    with m1:
        st.metric("Session State", status_str)
    with m2:
        st.metric("Session Timer", timer_str)
    with m3:
        st.metric("Anonymous Tracks", len(st.session_state.live_track_events))
    with m4:
        st.metric("Visual Quality", st.session_state.studio_last_quality.get("lighting", "—"))
    with m5:
        ffmpeg_ready = shutil.which("ffmpeg") is not None
        st.metric("FFmpeg Demux", "Available" if ffmpeg_ready else "WAV/Sim Mode")

    # 2. Session Setup & Lifecycle Controls Deck
    st.markdown("<div style='margin-top: 0.9rem;'></div>", unsafe_allow_html=True)
    with st.container():
        st.markdown(
            f"<div style='background-color: {t['bg_card']}; border: 1px solid {t['border_subtle']}; "
            f"border-radius: 8px; padding: 1rem 1.2rem; margin-bottom: 1rem;'>"
            f"<div style='font-size: 0.9rem; font-weight: 700; color: {t['text_primary']}; margin-bottom: 0.5rem;'>"
            f"Session Configuration &amp; Lifecycle Controller</div>",
            unsafe_allow_html=True,
        )

        c_meta1, c_meta2, c_meta3, c_meta4 = st.columns([2, 1, 1, 1])
        with c_meta1:
            session_title = st.text_input(
                "Session Title",
                value=st.session_state.get("session_title", "Lecture: Multimodal Data Systems"),
                disabled=is_active,
                key="input_session_title",
            )
            st.session_state["session_title"] = session_title
        with c_meta2:
            session_subject = st.text_input(
                "Subject / Course",
                value=st.session_state.get("session_subject", "CS-401"),
                disabled=is_active,
                key="input_session_subject",
            )
            st.session_state["session_subject"] = session_subject
        with c_meta3:
            session_type = st.selectbox(
                "Session Type",
                options=["lecture", "interactive_seminar", "lab_workshop", "quiet_study_or_exam"],
                disabled=is_active,
                format_func=lambda s: s.replace("_", " ").title(),
                key="input_session_type",
            )
        with c_meta4:
            planned_mins = st.number_input(
                "Planned Duration (min)",
                min_value=1,
                max_value=240,
                value=45,
                disabled=is_active,
                key="input_planned_mins",
            )

        consent_confirmed = st.checkbox(
            "I confirm that classroom participants have been notified and authorized anonymous local observational analysis (no biometric templates or emotion scoring).",
            value=st.session_state.get("classroom_consent_confirmed", False),
            disabled=is_active,
            key="chk_classroom_consent",
        )
        st.session_state["classroom_consent_confirmed"] = consent_confirmed

        if is_active:
            progress_ratio = min(1.0, elapsed_sec / max(1.0, float(planned_mins) * 60.0))
            st.progress(
                progress_ratio,
                text=f"Session Progress: {int(elapsed_sec)}s / {int(planned_mins) * 60}s target",
            )

        # Lifecycle Action Buttons
        b1, b2, b3, b4 = st.columns(4)
        with b1:
            if st.button(
                "▶ Start Session",
                type="primary",
                use_container_width=True,
                disabled=is_active,
                key="btn_studio_start",
            ):
                try:
                    enforce_sensor_consent(
                        consent_confirmed,
                        config=config,
                        mode="synthetic_demo" if config.demo_mode else "live",
                    )
                except Exception as exc:
                    st.error(str(exc))
                else:
                    new_sid = session_service.start_session(
                        title=session_title.strip() or "Untitled Session",
                        subject=session_subject.strip() or "General",
                        session_type=session_type,
                        is_demo=bool(config.demo_mode),
                    )
                    st.session_state.current_session_id = new_sid
                    st.session_state.selected_session_id = new_sid
                    st.session_state.session_start_time = time.time()
                    st.session_state.session_accumulated_seconds = 0.0
                    st.session_state.session_active = True
                    st.session_state.session_paused = False
                    st.session_state.live_track_events = {}
                    st.session_state.live_raw_tracking_records = []
                    st.session_state.studio_completed_sid = None
                    st.success(f"Started session `{new_sid}`")
                    st.rerun()

        with b2:
            if st.button(
                "⏸ Pause",
                use_container_width=True,
                disabled=(not is_active or is_paused),
                key="btn_studio_pause",
            ):
                now = time.time()
                start_t = st.session_state.session_start_time or now
                st.session_state.session_accumulated_seconds += now - start_t
                st.session_state.session_paused = True
                st.session_state.session_start_time = None
                if st.session_state.current_session_id:
                    db.update_session_status(
                        st.session_state.current_session_id,
                        SessionStatus.PAUSED.value,
                        duration_seconds=st.session_state.session_accumulated_seconds,
                    )
                st.rerun()

        with b3:
            if st.button(
                "▶ Resume",
                use_container_width=True,
                disabled=(not is_active or not is_paused),
                key="btn_studio_resume",
            ):
                st.session_state.session_start_time = time.time()
                st.session_state.session_paused = False
                if st.session_state.current_session_id:
                    db.update_session_status(st.session_state.current_session_id, SessionStatus.ACTIVE.value)
                st.rerun()

        with b4:
            with st.popover("⏹ Stop & Finalize", use_container_width=True, disabled=not is_active):
                st.warning(
                    "Finalizing evaluates presence attendance, synchronizes multimodal windows, and saves recommendations."
                )
                if st.button(
                    "Confirm Finalize",
                    type="primary",
                    use_container_width=True,
                    key="btn_studio_confirm_stop",
                ):
                    total_elapsed = float(st.session_state.session_accumulated_seconds)
                    if st.session_state.session_start_time and not is_paused:
                        total_elapsed += time.time() - st.session_state.session_start_time
                    total_elapsed = max(1.0, total_elapsed)

                    sid = st.session_state.current_session_id
                    summary = session_service.finalize_session(
                        session_id=sid,
                        title=session_title,
                        elapsed_seconds=total_elapsed,
                        track_events=st.session_state.live_track_events,
                        attendance_engine=processing_service.attendance_engine,
                    )
                    if st.session_state.live_raw_tracking_records:
                        db.record_tracking_events_batch(st.session_state.live_raw_tracking_records)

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
                    st.session_state.studio_completed_sid = sid
                    st.success(f"Finalized session `{sid}` ({len(summary.records)} attendees).")
                    st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

    # Completion Workflow Banner
    if st.session_state.get("studio_completed_sid"):
        done_sid = st.session_state["studio_completed_sid"]
        render_alert_box(
            title=f"Session Completed & Ready for Review — `{done_sid}`",
            message="All multimodal windows, presence attendance records, and advisory suggestions are persisted. "
            "Navigate to <b>Attendance Manager</b> to confirm attendance or <b>Multimodal Analytics</b> to inspect trajectories.",
            level="success",
            icon="✓",
        )

    # 3. Media Ingestion Modes
    source_options = ["Synthetic Classroom Simulation", "Upload Local Audio File (WAV/MP3)"]
    if not config.demo_mode:
        source_options.extend(["Upload Local Video File (MP4/AVI/MOV)", "Live Webcam Feed"])

    input_method = st.radio(
        "Select Signal Ingestion Source:",
        options=source_options,
        horizontal=True,
        key="studio_source_radio",
    )

    col_view, col_metrics = st.columns([3, 2])

    # Mode A: Synthetic Simulation
    if input_method == "Synthetic Classroom Simulation":
        with col_view:
            st.markdown("##### Simulated Multi-Participant Stream")
            st.caption(
                "Demonstrates anonymous spatial bounding-box tracking, occlusion recovery, and optional synthetic acoustic analysis without hardware cameras."
            )
            sim_steps = st.slider(
                "Simulation Frames", min_value=6, max_value=30, value=12, step=1, key="sim_steps_slider"
            )
            include_synth_audio = st.checkbox(
                "Generate paired synthetic lecture audio track", value=True, key="chk_synth_audio"
            )
            run_sim = st.button(
                "▶ Run Synthetic Simulation", type="primary", use_container_width=True, key="btn_run_sim"
            )
            img_placeholder = st.empty()

        with col_metrics:
            st.markdown("##### Live Tracking Telemetry")
            telemetry_placeholder = st.empty()

        if run_sim:
            # Ensure a synthetic session exists in DB if user runs standalone simulation
            if not st.session_state.session_active:
                sim_sid = session_service.start_session(
                    title=f"[SIM] {session_title}",
                    subject=session_subject or "Synthetic Simulation",
                    session_type=session_type,
                    is_demo=True,
                )
                st.session_state.current_session_id = sim_sid
                st.session_state.selected_session_id = sim_sid
            else:
                sim_sid = st.session_state.current_session_id

            tracker: AnonymousFaceTracker = st.session_state.tracker
            tracker.reset()
            sim_events_map: Dict[int, List[float]] = {}
            sim_raw_records: List[Dict[str, Any]] = []

            for step in range(1, sim_steps + 1):
                timestamp = step * 0.5
                frame = np.ones((480, 640, 3), dtype=np.uint8) * 242
                cv2.rectangle(frame, (50, 20), (590, 82), (30, 52, 70), -1)
                cv2.putText(
                    frame,
                    "SYNTHETIC CLASSROOM STREAM (NO REAL FACES)",
                    (85, 58),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.58,
                    (235, 245, 255),
                    2,
                )

                dets = []
                # Track 1
                x1 = 100 + int(np.sin(step * 0.5) * 12)
                y1 = 185 + int(np.cos(step * 0.5) * 6)
                cv2.circle(frame, (x1 + 45, y1 + 55), 44, (175, 195, 220), -1)
                dets.append(RawDetection(FaceBoundingBox(x1, y1, 90, 110), 0.94, timestamp))

                # Track 2
                x2 = 275 + (step % 2) * 3
                y2 = 190
                cv2.circle(frame, (x2 + 45, y2 + 55), 44, (165, 185, 210), -1)
                dets.append(RawDetection(FaceBoundingBox(x2, y2, 90, 110), 0.91, timestamp))

                # Track 3 (temporary disappearance steps 4-6)
                if step not in (4, 5, 6):
                    x3 = 445 + int(np.cos(step * 0.4) * 8)
                    y3 = 188
                    cv2.circle(frame, (x3 + 45, y3 + 55), 44, (180, 190, 215), -1)
                    dets.append(RawDetection(FaceBoundingBox(x3, y3, 90, 110), 0.89, timestamp))

                result = tracker.update(dets, timestamp=timestamp)
                annotated = annotate_frame(frame, result, low_light=False, show_confidence=True)
                img_placeholder.image(annotated, channels="BGR", use_container_width=True)

                for t_obj in result.active_tracks:
                    tid = t_obj.track_id
                    sim_events_map.setdefault(tid, []).append(timestamp)
                    sim_raw_records.append(
                        {
                            "session_id": sim_sid,
                            "track_id": tid,
                            "timestamp": timestamp,
                            "bbox_x": t_obj.bbox.x,
                            "bbox_y": t_obj.bbox.y,
                            "bbox_w": t_obj.bbox.w,
                            "bbox_h": t_obj.bbox.h,
                            "confidence": t_obj.confidence,
                            "status": t_obj.status,
                        }
                    )
                    if st.session_state.session_active:
                        st.session_state.live_track_events.setdefault(tid, []).append(timestamp)
                        st.session_state.live_raw_tracking_records.append(sim_raw_records[-1])

                track_rows = [
                    {
                        "Track ID": f"#P_{tr.track_id}",
                        "Status": tr.status.replace("_", " ").title(),
                        "Confidence": f"{int(tr.confidence * 100)}%",
                        "Detections": tr.total_detections,
                        "Movement": f"{tr.movement_distance:.1f} px",
                    }
                    for tr in result.all_tracks
                ]
                telemetry_placeholder.dataframe(
                    pd.DataFrame(track_rows), use_container_width=True, hide_index=True
                )
                time.sleep(0.05)

            st.session_state.studio_last_quality["lighting"] = "Optimal (Synthetic)"

            # Optionally synthesize matching lecture audio metrics & finalize standalone sim
            audio_dicts: List[Dict[str, Any]] = []
            dur_s = max(5.0, sim_steps * 0.5)
            if include_synth_audio:
                sig = AudioAnalyzer.generate_synthetic_audio(
                    duration_seconds=dur_s, sample_rate=config.audio.sample_rate
                )
                a_report = processing_service.audio_analyzer.analyze_audio_signal(
                    sig, sample_rate=config.audio.sample_rate
                )
                audio_dicts = [m.to_dict() for m in a_report.metrics]
                db.record_audio_metrics_batch(sim_sid, audio_dicts)
                st.session_state.studio_last_quality["audio_status"] = (
                    f"Synthetic Audio ({a_report.window_count} windows)"
                )

            if not st.session_state.session_active:
                session_service.finalize_session(
                    session_id=sim_sid,
                    title=f"[SIM] {session_title}",
                    elapsed_seconds=dur_s,
                    track_events=sim_events_map,
                    attendance_engine=processing_service.attendance_engine,
                )
                if sim_raw_records:
                    db.record_tracking_events_batch(sim_raw_records)
                processing_service.process_and_persist_multimodal_timeline(
                    session_id=sim_sid,
                    duration_seconds=dur_s,
                    tracking_events=sim_raw_records,
                    audio_metrics=audio_dicts,
                )
                st.session_state.studio_completed_sid = sim_sid

            st.success(f"Simulation completed ({sim_steps} frames) and persisted to session `{sim_sid}`.")

    # Mode B: Optional Local Audio Input
    elif input_method == "Upload Local Audio File (WAV/MP3)":
        with col_view:
            st.markdown("##### Optional Classroom Audio Stream Analysis")
            st.caption(
                "Upload a local WAV, MP3, FLAC, or OGG file to compute windowed RMS, ZCR, and VAD acoustic metrics."
            )
            uploaded_audio = st.file_uploader(
                "Select Audio File", type=["wav", "mp3", "flac", "ogg"], key="uploader_audio"
            )
        with col_metrics:
            st.markdown("##### Acoustic Quality & VAD Metrics")
            audio_metrics_box = st.empty()

        if uploaded_audio:
            try:
                enforce_sensor_consent(consent_confirmed, config=config, mode="audio_upload")
                clean_name = sanitize_filename(uploaded_audio.name)
                suffix = Path(clean_name).suffix.lower()
                if suffix not in config.security.allowed_audio_extensions:
                    st.error(f"Unsupported audio format '{suffix}'.")
                    return

                with SafeTemporaryFile(suffix=suffix) as temp_audio_path:
                    max_b = config.security.max_audio_upload_size_mb * 1024 * 1024
                    save_uploaded_file_chunked(uploaded_audio, temp_audio_path, suffix, max_bytes=max_b)

                    target_sid = st.session_state.current_session_id or session_service.start_session(
                        title=f"Audio Session: {clean_name}",
                        subject=session_subject,
                        session_type=session_type,
                    )
                    st.session_state.current_session_id = target_sid
                    st.session_state.selected_session_id = target_sid

                    if st.button("▶ Analyze Local Audio Stream", type="primary", use_container_width=True):
                        with st.spinner("Computing acoustic energy & Voice Activity Detection..."):
                            signal, sr = AudioSourceLoader.load_audio(
                                temp_audio_path, target_sr=config.audio.sample_rate
                            )
                            report = processing_service.audio_analyzer.analyze_audio_signal(
                                signal, sample_rate=sr
                            )
                            dicts = [m.to_dict() for m in report.metrics]
                            db.record_audio_metrics_batch(target_sid, dicts)

                            if not st.session_state.session_active:
                                processing_service.process_and_persist_multimodal_timeline(
                                    session_id=target_sid,
                                    duration_seconds=max(1.0, report.total_duration_seconds),
                                    tracking_events=[],
                                    audio_metrics=dicts,
                                )
                                db.close_session(
                                    target_sid, duration_seconds=max(1.0, report.total_duration_seconds)
                                )

                            st.session_state.studio_last_quality["audio_status"] = (
                                f"{report.window_count} windows analyzed"
                            )
                            audio_metrics_box.dataframe(
                                pd.DataFrame(dicts[:20]), use_container_width=True, hide_index=True
                            )
                            st.success(
                                f"Analyzed {report.window_count} audio windows ({report.total_duration_seconds:.1f}s) for `{target_sid}`."
                            )
            except Exception as exc:
                st.error(f"Audio ingestion failed: {exc}")

    # Mode C: Local Video Upload
    elif input_method == "Upload Local Video File (MP4/AVI/MOV)":
        uploaded_video = st.file_uploader(
            "Upload Local Classroom Video (MP4, AVI, MOV)", type=["mp4", "avi", "mov"], key="uploader_video"
        )
        with col_view:
            video_placeholder = st.empty()
        with col_metrics:
            video_telemetry = st.empty()

        if uploaded_video:
            try:
                enforce_sensor_consent(consent_confirmed, config=config, mode="video_upload")
                clean_name = sanitize_filename(uploaded_video.name)
                suffix = Path(clean_name).suffix.lower()
                if suffix not in config.security.allowed_video_extensions:
                    st.error(f"Unsupported video format '{suffix}'.")
                    return

                with SafeTemporaryFile(suffix=suffix) as temp_path:
                    max_b = config.security.max_upload_size_mb * 1024 * 1024
                    save_uploaded_file_chunked(uploaded_video, temp_path, suffix, max_bytes=max_b)

                    with VideoSource(temp_path) as vsource:
                        if not vsource.is_opened():
                            st.error(
                                "Unable to open uploaded video container. Verify encoding or container integrity."
                            )
                            return

                        props = vsource.get_properties()
                        total_frames = int(props.get("total_frames", props.get("frame_count", 0)) or 0)
                        fps = float(props.get("fps", 15.0) or 15.0)
                        st.info(
                            f"Validated `{clean_name}` ({props.get('width', 0)}x{props.get('height', 0)} @ {fps:.1f} FPS, {total_frames} frames)"
                        )

                        max_budget = min(150, total_frames) if total_frames > 10 else 30
                        max_frames = st.slider(
                            "Process Frame Budget",
                            min_value=5,
                            max_value=max(10, max_budget),
                            value=min(30, max_budget),
                        )

                        if st.button("▶ Process Local Video", type="primary", use_container_width=True):
                            detector = _get_or_init_detector(config)
                            if detector is None:
                                st.error(
                                    "FaceDetector not initialized. Run `python scripts/setup_models.py` to verify local weights."
                                )
                                return

                            tracker = AnonymousFaceTracker(
                                iou_threshold=config.vision.track_iou_threshold,
                                max_inactive_frames=config.vision.track_max_inactive_frames,
                            )
                            vid_sid = st.session_state.current_session_id or session_service.start_session(
                                title=session_title or f"Video: {clean_name}",
                                subject=session_subject,
                                session_type=session_type,
                            )
                            st.session_state.current_session_id = vid_sid
                            st.session_state.selected_session_id = vid_sid

                            with st.spinner("Attempting local audio track extraction..."):
                                audio_dicts = processing_service.extract_and_analyze_video_audio(
                                    vid_sid, temp_path
                                )

                            frame_idx = 0
                            vid_events: Dict[int, List[float]] = {}
                            vid_raw: List[Dict[str, Any]] = []
                            prog = st.progress(0.0)

                            while frame_idx < max_frames:
                                ret, frame = vsource.read_frame()
                                if not ret or frame is None:
                                    break
                                frame_idx += 1
                                ts = frame_idx / (fps if fps > 0 else 15.0)
                                light_diag = evaluate_lighting_detailed(frame)
                                is_blur, _ = evaluate_frame_blur(frame)
                                st.session_state.studio_last_quality["lighting"] = str(
                                    light_diag["status"]
                                ).title()

                                detections, meta = detector.detect_faces(frame, timestamp=ts)
                                result = tracker.update(detections, timestamp=ts)
                                annotated = annotate_frame(
                                    frame, result, low_light=meta.get("low_light", False), is_blurred=is_blur
                                )
                                video_placeholder.image(annotated, channels="BGR", use_container_width=True)

                                for trk in result.active_tracks:
                                    vid_events.setdefault(trk.track_id, []).append(ts)
                                    row = {
                                        "session_id": vid_sid,
                                        "track_id": trk.track_id,
                                        "timestamp": ts,
                                        "bbox_x": trk.bbox.x,
                                        "bbox_y": trk.bbox.y,
                                        "bbox_w": trk.bbox.w,
                                        "bbox_h": trk.bbox.h,
                                        "confidence": trk.confidence,
                                        "status": trk.status,
                                    }
                                    vid_raw.append(row)
                                    if st.session_state.session_active:
                                        st.session_state.live_track_events.setdefault(
                                            trk.track_id, []
                                        ).append(ts)
                                        st.session_state.live_raw_tracking_records.append(row)

                                if result.all_tracks:
                                    video_telemetry.dataframe(
                                        pd.DataFrame(
                                            [
                                                {
                                                    "Track ID": f"#P_{tr.track_id}",
                                                    "Status": tr.status,
                                                    "Confidence": f"{int(tr.confidence * 100)}%",
                                                    "Detections": tr.total_detections,
                                                }
                                                for tr in result.all_tracks
                                            ]
                                        ),
                                        use_container_width=True,
                                        hide_index=True,
                                    )
                                prog.progress(frame_idx / max_frames)

                            if not st.session_state.session_active:
                                dur_s = max(1.0, frame_idx / fps)
                                session_service.finalize_session(
                                    session_id=vid_sid,
                                    title=session_title,
                                    elapsed_seconds=dur_s,
                                    track_events=vid_events,
                                    attendance_engine=processing_service.attendance_engine,
                                )
                                if vid_raw:
                                    db.record_tracking_events_batch(vid_raw)
                                processing_service.process_and_persist_multimodal_timeline(
                                    session_id=vid_sid,
                                    duration_seconds=dur_s,
                                    tracking_events=vid_raw,
                                    audio_metrics=audio_dicts,
                                )
                                st.session_state.studio_completed_sid = vid_sid
                            st.success(
                                f"Processed {frame_idx} frames safely (raw media file immediately unlinked)."
                            )
            except Exception as exc:
                st.error(f"Video upload validation or processing failed: {exc}")

    # Mode D: Live Webcam Feed
    elif input_method == "Live Webcam Feed":
        cam_idx = st.number_input(
            "Camera Device Index",
            min_value=0,
            max_value=5,
            value=int(config.vision.camera_index),
            key="live_cam_idx",
        )
        mic_ok = MicrophoneCapture.is_available()
        st.caption(
            f"Microphone Hardware Status: {'Detected' if mic_ok else 'Unavailable / No input channels'}"
        )

        with col_view:
            cam_placeholder = st.empty()
            enable_cam = st.toggle("Activate Consent-Gated Local Webcam", value=False, key="toggle_live_cam")
        with col_metrics:
            cam_telemetry = st.empty()

        if enable_cam:
            try:
                enforce_sensor_consent(consent_confirmed, config=config, mode="webcam")
            except Exception as exc:
                st.error(str(exc))
                return

            with VideoSource(
                source=int(cam_idx),
                target_width=config.vision.frame_width,
                target_height=config.vision.frame_height,
            ) as source:
                if not source.is_opened():
                    st.warning(
                        f"Camera device index {cam_idx} could not be opened. Ensure webcam permissions are enabled and no other application locks the camera."
                    )
                else:
                    detector = _get_or_init_detector(config)
                    tracker = st.session_state.tracker
                    start_epoch = time.time()
                    for _ in range(40):
                        ret, frame = source.read_frame()
                        if not ret or frame is None:
                            break
                        ts = time.time() - start_epoch
                        if detector:
                            dets, meta = detector.detect_faces(frame, timestamp=ts)
                            res = tracker.update(dets, timestamp=ts)
                            annotated = annotate_frame(frame, res, low_light=meta.get("low_light", False))
                            if st.session_state.session_active:
                                sid = st.session_state.current_session_id
                                for trk in res.active_tracks:
                                    st.session_state.live_track_events.setdefault(trk.track_id, []).append(ts)
                                    st.session_state.live_raw_tracking_records.append(
                                        {
                                            "session_id": sid,
                                            "track_id": trk.track_id,
                                            "timestamp": ts,
                                            "bbox_x": trk.bbox.x,
                                            "bbox_y": trk.bbox.y,
                                            "bbox_w": trk.bbox.w,
                                            "bbox_h": trk.bbox.h,
                                            "confidence": trk.confidence,
                                            "status": trk.status,
                                        }
                                    )
                            if res.all_tracks:
                                cam_telemetry.dataframe(
                                    pd.DataFrame(
                                        [
                                            {
                                                "Track ID": f"#P_{tr.track_id}",
                                                "Status": tr.status,
                                                "Conf": f"{int(tr.confidence * 100)}%",
                                            }
                                            for tr in res.all_tracks
                                        ]
                                    ),
                                    use_container_width=True,
                                    hide_index=True,
                                )
                        else:
                            annotated = frame
                        cam_placeholder.image(annotated, channels="BGR", use_container_width=True)
                        time.sleep(0.04)
