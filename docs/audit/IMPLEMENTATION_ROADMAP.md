# Implementation & Remediation Roadmap: OBSERVOX

**Project:** Multimodal Attendance & Engagement Agent  
**Auditor:** Senior Software Architect  
**Date:** November 2026  
**Document:** `docs/audit/IMPLEMENTATION_ROADMAP.md`

---

## 1. Executive Strategy & Order of Implementation

This roadmap establishes a prioritized, phased engineering plan to remediate all findings discovered during the Phase 0 audit.

The implementation order is strictly ordered by **severity, stability risk, and user value**:

```mermaid
flowchart TD
    P1["Phase 1: Critical Stability & Bug Remediation<br/>• Fix KeyError 'frame_count'<br/>• Fix demo_recommendations crash<br/>• Fix test_edge_cases keyword bug<br/>• Streamlit Cloud Visibility toggle"]
    
    P2["Phase 2: Multimodal UI Pipeline Integration<br/>• Wire audio extraction during video upload<br/>• Wire MultimodalSynchronizer in session finalize<br/>• Wire MultimodalFusionEngine & scoring<br/>• Wire TeachingRecommendationEngine in UI"]
    
    P3["Phase 3: Architectural Modularization<br/>• Refactor app.py into modular ui/views/<br/>• Bind Section 7 settings reactively to session state<br/>• Enhance Complete Session Report CSV export<br/>• Eliminate dead code & unused imports"]
    
    P4["Phase 4: Production Readiness & Cloud WebRTC<br/>• Add browser-side WebRTC camera input<br/>• Stream chunked file uploads (anti-OOM)<br/>• Add Streamlit AppTest test suite<br/>• WAL mode for SQLite"]

    P1 --> P2 --> P3 --> P4
```

---

## 2. Phase 1: Critical Stability & Bug Remediation

**Objective:** Eliminate all crashes, runtime exceptions, and deployment barriers without altering core architecture.

### Scope of Work:
1. **Fix Video Upload Crash (AUD-01 / DEBT-01):**
   - In `app.py`, update `props['frame_count']` to `props.get('total_frames', props.get('frame_count', 0))`.
2. **Fix Demo Script Re-execution Crash (AUD-04 / DEBT-04):**
   - In `scripts/demo_recommendations.py`, generate a dynamic UTC timestamped session ID (`demo-pedagogical-{timestamp}`) rather than the hardcoded static string `demo-pedagogical-session-001`.
3. **Fix Test Suite Keyword Mismatch (AUD-05 / DEBT-06):**
   - In `tests/test_edge_cases.py:134`, change `target_sample_rate=16000` to `target_sr=16000`. Narrow `pytest.raises` to `(ValueError, RuntimeError)`.
4. **Fix NoneType Duration Formatting (AUD-10 / DEBT-12):**
   - In `app.py:902`, change `summary.get('duration_seconds', 0.0)` to `(summary.get('duration_seconds') or 0.0)`.
5. **Streamlit Cloud Visibility Toggle (AUD-03):**
   - In Streamlit Cloud dashboard, switch app visibility from "Private" to "Public".

### Verification Criteria:
- Uploading an MP4 video file in Section 2 no longer raises `KeyError`.
- `python scripts/demo_recommendations.py` executes repeatedly with exit code 0.
- All 70 existing pytest unit tests pass with clean assertions.
- Live URL `https://observox.streamlit.app/` renders publicly without OAuth login.

---

## 3. Phase 2: Multimodal UI Pipeline Integration

**Objective:** Connect the disconnected audio analysis, multimodal fusion, and pedagogical advice engines to the live and recorded session workflows in `app.py`.

### Scope of Work:
1. **Audio Extraction from Uploaded Video:**
   - In Section 2 (`Upload Video File`), when a video file is processed, invoke `AudioSourceLoader.load_audio(temp_path)` to extract the audio track.
   - Run `AudioAnalyzer.analyze_audio_signal(signal)` to compute windowed acoustic metrics.
   - Store audio metrics into `db.record_audio_metrics_batch(session_id, metrics)`.
2. **End-to-End Session Finalization:**
   - In `render_live_recorded_session()` when clicking **"⏹ Finalize Session"**:
     1. Retrieve recorded tracking events and audio metrics for `session_id`.
     2. Invoke `MultimodalSynchronizer.synchronize_streams(elapsed, tracking_events, audio_metrics)`.
     3. Invoke `MultimodalFusionEngine.score_session(windows)` and save scores via `db.record_fusion_scores_batch()`.
     4. Invoke `TeachingRecommendationEngine.evaluate_timeline(session_id, scores)` and save recommendations via `db.record_recommendations_batch()`.
     5. Calculate attendance via `PresenceAttendanceEngine.evaluate_session()` and save records.
     6. Update session status to `COMPLETED`.
3. **Handle Modality Fallbacks:**
   - If audio is unavailable (e.g. video file with no audio track or camera without microphone), pass an empty audio list so `MultimodalFusionEngine` cleanly applies its vision-only reweighting logic with discounted confidence.

### Verification Criteria:
- Finalizing a session in Section 2 immediately populates data in Section 4 (Engagement Analytics), Section 5 (Teaching Suggestions), and Section 6 (Session Reports).
- Zero mock demo data required to see multimodal charts and pedagogical cards for user sessions.

---

## 4. Phase 3: Architectural Modularization & Clean Refactoring

**Objective:** Decompose the 1,086-line monolithic `app.py` into clean, maintainable view modules, make settings functional, and enhance CSV exports.

### Scope of Work:
1. **Modularize Presentation Layer (AUD-08 / DEBT-03):**
   - Create package `src/attendance_agent/ui/`:
     - `views/overview.py`: Renders Section 1.
     - `views/session.py`: Renders Section 2.
     - `views/attendance.py`: Renders Section 3.
     - `views/analytics.py`: Renders Section 4.
     - `views/suggestions.py`: Renders Section 5.
     - `views/reports.py`: Renders Section 6.
     - `views/settings.py`: Renders Section 7.
   - Reduce root `app.py` to $< 100$ lines acting as tab orchestrator.
2. **Make Settings Reactive (AUD-06 / DEBT-05):**
   - Store Section 7 slider values in `st.session_state["config_overrides"]`.
   - In view controllers, instantiate engines using session-state overrides when available.
3. **Comprehensive Multi-Table CSV Export (AUD-07):**
   - In Section 6, replace the attendance-only export with a comprehensive export containing Attendance, Activity Timeline, Acoustic Metrics, and Teaching Recommendations.
4. **Dead Code & Unused Imports Cleanup (AUD-09 / DEBT-09):**
   - Remove unused imports (`uuid`, `json`, `px`, etc.) across all files.

### Verification Criteria:
- Application structure is clean, modular, and easy to maintain.
- Sliders in Section 7 immediately alter detection and scoring parameters in Section 2.
- Session report download contains all four analytic tables.

---

## 5. Phase 4: Production Hardening, Cloud WebRTC & Test Expansion

**Objective:** Support browser webcams on Streamlit Cloud, guard against resource exhaustion, and achieve high integration test coverage.

### Scope of Work:
1. **Cloud Browser Webcam Support:**
   - Integrate `streamlit-webrtc` or `st.camera_input` for client-side browser video capture, resolving server-side camera limitations on headless cloud containers.
2. **Chunked Video File Ingestion (DEBT-10):**
   - Stream uploaded videos using `shutil.copyfileobj()` in 1MB chunks to prevent memory spikes on constrained instances.
3. **SQLite WAL Mode:**
   - Enable `PRAGMA journal_mode=WAL;` in `database.py` for concurrent read/write throughput during continuous tracking.
4. **Comprehensive Automated Test Expansion:**
   - Implement `tests/test_ui_app.py` using `streamlit.testing.v1.AppTest`.
   - Implement `tests/test_scripts_smoke.py` verifying all 4 demo scripts.
   - Implement `tests/test_video_upload_pipeline.py` testing full video ingestion.

### Verification Criteria:
- Webcams function directly within client browsers on `observox.streamlit.app`.
- Large video files upload without memory exhaustion.
- Automated test count increases from 70 to $\ge 85$ tests with UI and script coverage.

---

## 6. Summary of System Status

| Dimension | Current Verified State | Post-Remediation State |
| :--- | :--- | :--- |
| **Test Suite** | 70 passed in 97.7s (unit/module coverage) | $\ge 85$ passed (including UI & script tests) |
| **Video Upload** | Broken (`KeyError: 'frame_count'`) | Fully functional with audio demuxing |
| **Multimodal UI Pipeline** | Disconnected (Live sessions omit audio/fusion) | Unified end-to-end operational flow |
| **Configuration Controls**| Static / Cosmetic | Reactive runtime overrides |
| **Code Structure** | Monolithic (`app.py`: 1,086 lines) | Modular (`ui/views/` architecture) |
| **Deployment Visibility** | Private (HTTP 303 OAuth redirect) | Publicly accessible at `observox.streamlit.app` |
| **Privacy & Security** | 100% compliant (no biometric embeddings, parameterized SQL) | Preserved and reinforced |

---

> [!IMPORTANT]
> **STOP — AUDIT COMPLETE**  
> In compliance with Phase 0 audit guidelines:
> - No source code has been altered or deleted.
> - All findings and verifications have been committed to the 6 deliverables under `docs/audit/`.
> - Awaiting explicit user approval before proceeding to implementation.

