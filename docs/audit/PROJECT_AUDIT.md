# Project Audit: OBSERVOX (Multimodal Attendance & Engagement Agent)

**Audit Date:** November 2026  
**Auditor:** Senior Software Architect, AI/ML & Computer Vision Engineer, Security Engineer, Code Quality Auditor  
**Repository:** `https://github.com/TiPoPoNi/multimodal-attendance-agent`  
**Live Deployment:** `https://observox.streamlit.app/`  
**Target Baseline Commit:** `025206b` (`main`)  
**Test Suite Status:** 70 passed in 97.73s (Verified)

---

## 1. Executive Summary

OBSERVOX (Multimodal Attendance & Engagement Agent) is designed as a local-first, privacy-preserving classroom analytics and decision-support tool. It integrates four core operational domains:
1. **Computer Vision & Face Tracking:** MediaPipe FaceDetector Tasks API (`blaze_face_short_range.task`) and an anonymous IoU-based bounding-box tracker.
2. **Acoustic Signal Processing:** Zero-Crossing Rate (ZCR) and Root Mean Square (RMS) energy extraction via Librosa, SoundFile, and SoundDevice.
3. **Multimodal Fusion & Scoring:** Timeline window synchronization binning visual presence, motion, and acoustic signals into an explainable 0–100 activity proxy.
4. **Pedagogical Recommendation Agent:** Deterministic rule-based decision support heuristics with cooldown deduplication and priority rankings.

While the underlying algorithm modules in `src/attendance_agent/` are functionally robust and comprehensively covered by unit tests (70 passing tests), this audit identified **critical architectural disconnects** in `app.py`, including a **fatal runtime exception on video upload**, an **unwired multimodal pipeline during live/uploaded sessions**, **non-functional cosmetic configuration controls**, and **duplicate session ID crashes** in demonstration scripts.

---

## 2. Codebase Inventory

| File Path | Lines | Size (KB) | Functional Role | Status |
| :--- | :--- | :--- | :--- | :--- |
| `app.py` | 1,086 | 47.4 | Main Streamlit Application (7 tabs) | Partially Broken & Decoupled |
| `requirements.txt` | 15 | 0.3 | Python dependencies (pinned >=) | Verified |
| `packages.txt` | 5 | 0.1 | Linux system packages (`libgl1`, `ffmpeg`, etc.) | Verified |
| `pytest.ini` | 4 | 0.1 | Pytest discovery & Pythonpath configuration | Verified |
| `.env.example` | 37 | 1.1 | Environment variables template | Verified |
| `README.md` | 407 | 20.2 | System documentation & architecture guide | Discrepancies Found |
| `src/attendance_agent/config.py` | 152 | 6.1 | Dataclass settings with singleton accessor | Verified |
| `src/attendance_agent/models.py` | 176 | 4.1 | Domain dataclasses & enumerations | Verified |
| `src/attendance_agent/utils/logger.py` | 74 | 2.0 | Structured logging configuration | Verified |
| `src/attendance_agent/storage/database.py` | 809 | 28.1 | SQLite DatabaseManager with parameterized CRUD | Verified |
| `src/attendance_agent/vision/detector.py` | 228 | 7.2 | MediaPipe Tasks API face detector wrapper | Verified |
| `src/attendance_agent/vision/tracker.py` | 245 | 8.9 | Anonymous IoU face tracker | Verified |
| `src/attendance_agent/vision/capture.py` | 249 | 7.3 | OpenCV VideoCapture & frame annotation | Bug Found |
| `src/attendance_agent/vision/attendance.py` | 494 | 18.4 | Presence intervals & attendance evaluation | Verified |
| `src/attendance_agent/audio/capture.py` | 248 | 8.2 | Audio loader, mono conversion, mic capture | Verified |
| `src/attendance_agent/audio/analyzer.py` | 364 | 13.1 | RMS, ZCR, silence & noise classification | Verified |
| `src/attendance_agent/fusion/synchronizer.py`| 221 | 8.7 | Cross-modal window alignment | Verified |
| `src/attendance_agent/fusion/scoring.py` | 310 | 11.5 | Explainable 0–100 activity proxy scorer | Verified |
| `src/attendance_agent/agent/recommendations.py`| 478 | 19.1 | Rule-based pedagogical recommendation engine | Verified |
| `src/attendance_agent/analytics/reports.py` | 336 | 12.5 | Analytical summaries & demo session generator| Verified |
| `scripts/demo_vision.py` | 118 | 3.8 | Vision CLI demo | Verified |
| `scripts/demo_audio.py` | 72 | 2.7 | Audio CLI demo | Verified |
| `scripts/demo_fusion.py` | 100 | 4.9 | Multimodal fusion CLI demo | Verified |
| `scripts/demo_recommendations.py` | 130 | 4.9 | Pedagogical advice CLI demo | Bug Found |
| `tests/test_attendance.py` | 259 | 9.0 | Attendance calculations & roster mapping tests | Verified (8 passed) |
| `tests/test_audio.py` | 188 | 7.0 | Acoustic energy, ZCR, & silence tests | Verified (10 passed) |
| `tests/test_config.py` | 87 | 2.8 | Configuration & path initialization tests | Verified (4 passed) |
| `tests/test_database.py` | 173 | 5.5 | SQLite schema & foreign key tests | Verified (5 passed) |
| `tests/test_edge_cases.py` | 227 | 8.9 | Robustness & fault tolerance tests | Verified (10 passed)* |
| `tests/test_fusion.py` | 249 | 8.8 | Cross-modal synchronization & weights tests | Verified (7 passed) |
| `tests/test_recommendations.py` | 245 | 9.4 | Rule evaluation & cooldown tests | Verified (10 passed) |
| `tests/test_reports.py` | 86 | 2.9 | Reporting & demo session tests | Verified (3 passed) |
| `tests/test_tracker.py` | 169 | 6.2 | IoU matching & occlusion recovery tests | Verified (7 passed) |
| `tests/test_vision.py` | 85 | 3.1 | MediaPipe wrapper & bounding box tests | Verified (5 passed) |

*\*Note: `test_edge_cases.py` passes but contains a masked keyword argument bug on line 134.*

---

## 3. Verification Matrix: Documentation Claims vs. Implementation Reality

| Capability / Claim in README | Implementation Reality | Audit Assessment |
| :--- | :--- | :--- |
| **"Operates 100% offline with zero external LLM dependencies, no cloud data transmission"** | Local rule engine and MediaPipe model are local. However, `FaceDetectorWrapper.__init__` in `detector.py` attempts `urllib.request.urlretrieve` from `storage.googleapis.com` if `blaze_face_short_range.task` is missing. | **Partially Verified / Discrepancy** |
| **"Anonymous Face Tracking: OpenCV + MediaPipe... IoU matching, timeout pruning"** | Implemented cleanly in `tracker.py` using greedy IoU sorting. Bounding boxes are tracked anonymously. No facial embeddings or biometric profiles are computed or persisted. | **Verified** |
| **"Presence-Based Attendance Engine... 4-tier classification"** | Implemented in `attendance.py`. Correctly computes contiguous presence intervals, deducts disappearances >30s, and classifies into `Present`, `Insufficient Presence`, `Pending Confirmation`, `Not Detected`. | **Verified** |
| **"Explainable Multimodal Fusion: Window-by-window alignment with explicit component point contributions"** | Implemented in `synchronizer.py` and `scoring.py`. Formula: $W_v \cdot \text{vis} + W_a \cdot \text{aud} + W_m \cdot \text{mov}$. Dynamically reweights if modality is missing and discounts confidence. | **Verified** |
| **"Rule-Based Teaching Agent: Deterministic pedagogical rules prioritizing alerts"** | Implemented in `recommendations.py`. 6 deterministic heuristic rules with 30s cooldown and priority sorting (Urgent > Warning > Medium > Info). Completely rule-based (not ML adaptive). | **Verified** |
| **"7 Core Sections in Streamlit Dashboard"** | Monolithic `app.py` renders all 7 tabs. However, live/uploaded sessions in Section 2 do **not** run audio, fusion, or recommendations. | **Partially Broken** |
| **"Upload Video File (MP4, AVI, MOV)"** | Crashes immediately with `KeyError: 'frame_count'` because `capture.py` returns `total_frames`. | **Broken (Critical)** |
| **"Live Webcam Feed"** | Uses OpenCV DirectShow/V4L2 on the host machine. In headless environments (such as Streamlit Cloud), server-side webcam capture fails completely. | **Platform Limitation** |
| **"Teacher Roster Association"** | Manual assignment form in Section 3 maps track IDs to student names and persists in SQLite `participants` table. | **Verified** |

---

## 4. Audit Findings Summary

| ID | Title | File & Location | Severity |
| :--- | :--- | :--- | :--- |
| **AUD-01** | Fatal `KeyError: 'frame_count'` in Uploaded Video Processing | `app.py:469-471` | **Critical** |
| **AUD-02** | Complete Disconnect of Audio, Fusion, and Recommendations in Live/Uploaded Session Flow | `app.py:322-360, 473-513` | **Critical** |
| **AUD-03** | Streamlit Cloud Live App Blocked Behind Private Authentication | Live App (`observox.streamlit.app`) | **High** |
| **AUD-04** | Duplicate Session ID Crash on Demo Re-execution | `scripts/demo_recommendations.py:69-70` | **High** |
| **AUD-05** | Silent Parameter Name Mismatch in Robustness Test Suite | `tests/test_edge_cases.py:134` | **Medium** |
| **AUD-06** | Cosmetic / Non-Functional Settings Sliders in Section 7 | `app.py:993-1027` | **Medium** |
| **AUD-07** | Incomplete Session Report CSV Export | `app.py:978-986` | **Medium** |
| **AUD-08** | Monolithic Single-File Presentation Layer (1,086 lines) | `app.py` | **Medium** |
| **AUD-09** | 14 Unused Imports and Dead Code in Application Entry Point | `app.py:10-59` | **Low** |
| **AUD-10** | Unhandled `NoneType` in Session Duration Formatting | `app.py:902-903` | **Low** |
| **AUD-11** | Potential Windows File Lock on Temp Video Deletion | `app.py:516-517` | **Low** |
| **AUD-12** | Cloud Auto-Download Fallback Contradicts 100% Offline Claim | `src/attendance_agent/vision/detector.py:116-126`| **Informational** |

---

## 5. Detailed Findings & Issue Analysis

### AUD-01: Fatal `KeyError: 'frame_count'` in Uploaded Video Processing
- **File and Location:** [app.py:469-471](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/app.py#L469-L471)
- **Severity:** **Critical**
- **Actual Behavior:** In `render_live_recorded_session()`, after opening an uploaded video, the code attempts to display video metadata and set the frame budget slider:
  ```python
  props = vsource.get_properties()
  st.info(f"Loaded: `{uploaded_video.name}` (... {props['frame_count']} frames)")
  max_frames = st.slider("Process Frame Budget", ..., int(props["frame_count"]))
  ```
  However, in `attendance_agent.vision.capture.VideoSource.get_properties()` (lines 120-125), the dictionary key is explicitly named `"total_frames"`:
  ```python
  return {
      "opened": True,
      "is_live": self.is_live,
      "fps": fps if fps > 0 else 15.0,
      "total_frames": total_frames,
      "width": width,
      "height": height,
  }
  ```
- **Why It Is Problematic:** Any attempt by an instructor to upload an MP4, AVI, or MOV video immediately terminates with an unhandled `KeyError: 'frame_count'` exception, rendering the video upload feature completely unusable.
- **Recommended Correction:** Replace `props['frame_count']` with `props.get('total_frames', props.get('frame_count', 0))` in `app.py`.
- **Dependencies and Risks:** Zero risk to other modules. Immediate fix required.

---

### AUD-02: Complete Disconnect of Audio, Fusion, and Recommendations in Live/Uploaded Session Flow
- **File and Location:** [app.py:322-360](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/app.py#L322-L360) and [app.py:473-513](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/app.py#L473-L513)
- **Severity:** **Critical**
- **Actual Behavior:** 
  1. During uploaded video processing, frames are passed exclusively to `detector.detect_faces()` and `tracker.update()`. The audio track is never extracted via `AudioSourceLoader.load_audio()` or `extract_audio_from_video()`.
  2. When the user clicks **"⏹ Finalize Session"**, only `PresenceAttendanceEngine.evaluate_session()` is invoked. The session is closed, but:
     - No audio metrics are extracted or saved to `audio_metrics`.
     - `MultimodalSynchronizer` is never invoked.
     - `MultimodalFusionEngine` is never invoked; `fusion_scores` remains empty.
     - `TeachingRecommendationEngine` is never invoked; `recommendations` remains empty.
- **Why It Is Problematic:** The user is left wondering why Section 4 (Engagement Analytics), Section 5 (Teaching Suggestions), and Section 6 (Session Reports) are completely empty for any real or uploaded session. The full multimodal pipeline only functions when clicking "Load Synthetic Demo Session".
- **Recommended Correction:** Wire the complete pipeline in the finalize step or processing step:
  1. Extract audio if source is a video file or recording.
  2. Run `AudioAnalyzer.analyze_audio_signal()`.
  3. Run `MultimodalSynchronizer.synchronize_streams()`.
  4. Run `MultimodalFusionEngine.score_session()` and batch record scores.
  5. Run `TeachingRecommendationEngine.evaluate_timeline()` and batch record recommendations.
- **Dependencies and Risks:** Requires `ffmpeg` on the host to extract audio from video containers. Must handle audio-only or video-only sessions gracefully.

---

### AUD-03: Streamlit Cloud Live App Blocked Behind Private Authentication
- **File and Location:** Remote deployment: `https://observox.streamlit.app/`
- **Severity:** **High**
- **Actual Behavior:** Visiting `https://observox.streamlit.app/` returns an HTTP 303 redirect to `https://share.streamlit.io/-/auth/app?redirect_uri=https%3A%2F%2Fobservox.streamlit.app%2F`. Users without direct workspace credentials cannot view or evaluate the application.
- **Why It Is Problematic:** Evaluators, recruiters, and end users are greeted with a Google OAuth sign-in / Streamlit login prompt and denied access.
- **Recommended Correction:** In the Streamlit Community Cloud administrative console:
  1. Open the App Settings for `observox`.
  2. Navigate to **Sharing & Permissions**.
  3. Toggle App Visibility from **"Private"** to **"Public"**.
- **Dependencies and Risks:** Purely an administrative toggle in the Streamlit Cloud dashboard; requires no code modifications.

---

### AUD-04: Duplicate Session ID Crash on Demo Script Re-execution
- **File and Location:** [scripts/demo_recommendations.py:69-70](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/scripts/demo_recommendations.py#L69-L70)
- **Severity:** **High**
- **Actual Behavior:** `scripts/demo_recommendations.py` hardcodes:
  ```python
  session_id = "demo-pedagogical-session-001"
  db.create_session(session_id, "Pedagogical Agent Demonstration")
  ```
  Running the script once succeeds. Running it a second time raises `sqlite3.IntegrityError: UNIQUE constraint failed: sessions.id`.
- **Why It Is Problematic:** Anyone running `python scripts/demo_recommendations.py` to verify the advice engine encounters a fatal SQLite integrity crash on repeat execution.
- **Recommended Correction:** Append a UTC timestamp or UUID to the demo session ID, matching the implementation in `reports.py`:
  ```python
  session_id = f"demo-pedagogical-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
  ```
- **Dependencies and Risks:** Low risk. Local script only.

---

### AUD-05: Silent Parameter Name Mismatch in Robustness Test Suite
- **File and Location:** [tests/test_edge_cases.py:134](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/tests/test_edge_cases.py#L134)
- **Severity:** **Medium**
- **Actual Behavior:** In `test_corrupt_audio_file()`:
  ```python
  with pytest.raises((ValueError, RuntimeError, Exception)):
      AudioSourceLoader.load_audio(corrupt_file, target_sample_rate=16000)
  ```
  `AudioSourceLoader.load_audio` defines the parameter as `target_sr: int = 16000`, not `target_sample_rate`.
  The test passes because `TypeError: load_audio() got an unexpected keyword argument 'target_sample_rate'` is caught by `Exception`.
- **Why It Is Problematic:** The test did not verify that corrupt audio bytes are handled cleanly by `soundfile` or `librosa`; it passed because Python raised a `TypeError` before reading the file.
- **Recommended Correction:** Change `target_sample_rate=16000` to `target_sr=16000`, and narrow `pytest.raises` to `(ValueError, RuntimeError)`.
- **Dependencies and Risks:** Test suite accuracy.

---

### AUD-06: Cosmetic / Non-Functional Settings Sliders in Section 7
- **File and Location:** [app.py:993-1027](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/app.py#L993-L1027)
- **Severity:** **Medium**
- **Actual Behavior:** Section 7 renders sliders for detection confidence, IoU overlap threshold, attendance percentage, audio thresholds, and multimodal weights. However, `config` is a frozen dataclass instance (`AppConfig`). The slider values are never written to `st.session_state`, `.env`, or the active engines.
- **Why It Is Problematic:** Instructors adjusting these sliders believe they are tuning detection sensitivity or attendance criteria, but the parameters throughout Sections 1-6 remain unchanged at their default `.env` values.
- **Recommended Correction:** Store runtime configuration overrides in `st.session_state["config_overrides"]` and pass them into engine constructors.
- **Dependencies and Risks:** Requires updating engine instantiation points in `app.py`.

---

### AUD-07: Incomplete Session Report CSV Export
- **File and Location:** [app.py:978-986](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/app.py#L978-L986)
- **Severity:** **Medium**
- **Actual Behavior:** The button **"📥 Download Complete Session Report CSV"** in Section 6 only writes `att["records"]` (the attendance records table) into the CSV buffer:
  ```python
  if att["records"]:
      pd.DataFrame(att["records"]).to_csv(csv_buf, index=False)
  ```
- **Why It Is Problematic:** Timeline activity scores, acoustic noise profiles, and teaching suggestions are omitted from the export despite the label advertising a "Complete Session Report".
- **Recommended Correction:** Combine summary metadata, attendance records, timeline metrics, and pedagogical suggestions into a multi-section CSV or export a structured ZIP containing `attendance.csv`, `timeline.csv`, and `teaching_advice.csv`.
- **Dependencies and Risks:** Low risk.

---

### AUD-08: Monolithic Single-File Presentation Layer
- **File and Location:** [app.py](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/app.py) (1,086 lines)
- **Severity:** **Medium**
- **Actual Behavior:** The entire user interface, video capture loop, simulation generators, session lifecycle management, SQL queries, and plotting code are contained in a single 1,086-line file.
- **Why It Is Problematic:** Violates Single Responsibility Principle; makes maintenance, modular unit testing of UI views, and concurrent feature development difficult.
- **Recommended Correction:** Refactor `app.py` into a thin layout shell that imports dedicated view modules from a new `src/attendance_agent/ui/` package (`views/overview.py`, `views/session.py`, `views/attendance.py`, `views/analytics.py`, `views/suggestions.py`, `views/reports.py`, `views/settings.py`).
- **Dependencies and Risks:** High architectural clarity gain; must preserve existing session state key conventions.

---

### AUD-09: 14 Unused Imports and Dead Code in Application Entry Point
- **File and Location:** [app.py:10-59](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/app.py#L10-L59)
- **Severity:** **Low**
- **Actual Behavior:** `app.py` imports `json`, `px`, `PRIORITY_RANK`, `TeachingRecommendationEngine`, `export_timeline_csv`, `AudioAnalysisReport`, `AudioAnalyzer`, `AudioSourceLoader`, `MultimodalFusionEngine`, `SessionActivityReport`, `WindowActivityScore`, `MultimodalSynchronizer`, `get_logger`, and `TrackingFrameResult` without referencing them anywhere in the file.
- **Why It Is Problematic:** Clutters namespace, slows import times, and creates confusion regarding which components are actually active.
- **Recommended Correction:** Clean up unused imports, or leverage them when resolving AUD-02 (pipeline integration).
- **Dependencies and Risks:** None.

---

### AUD-10: Unhandled `NoneType` in Session Duration Formatting
- **File and Location:** [app.py:902-903](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/app.py#L902-L903)
- **Severity:** **Low**
- **Actual Behavior:** 
  ```python
  st.caption(f"... Duration: **{int(summary.get('duration_seconds', 0.0) // 60)}m {int(summary.get('duration_seconds', 0.0) % 60)}s**")
  ```
  If `summary["duration_seconds"]` is `None` (which occurs if a session in SQLite has a `NULL` duration), `summary.get('duration_seconds', 0.0)` evaluates to `None`. Then `None // 60` raises `TypeError`.
- **Why It Is Problematic:** Viewing a corrupted or incomplete session summary crashes the reports tab.
- **Recommended Correction:** Use `(summary.get('duration_seconds') or 0.0)`.
- **Dependencies and Risks:** None.

---

### AUD-11: Potential Windows File Lock on Temp Video Deletion
- **File and Location:** [app.py:461-517](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/app.py#L461-L517)
- **Severity:** **Low**
- **Actual Behavior:** A video is written to a named temp file, opened with OpenCV `VideoCapture`, and then in `finally: Path(temp_path).unlink(missing_ok=True)` is called. If an exception occurs before `vsource.release()`, the file descriptor remains locked on Windows, raising `PermissionError: [WinError 32]`.
- **Why It Is Problematic:** Leaves orphaned temp files on the system and displays an unhandled OS error to Windows users.
- **Recommended Correction:** Wrap `vsource` in a context manager (`with VideoSource(temp_path) as vsource:`) to guarantee `release()` executes before the `unlink()` call in `finally`.
- **Dependencies and Risks:** Standard context manager pattern already implemented in `capture.py`.

---

### AUD-12: Cloud Auto-Download Fallback Contradicts 100% Offline Claim
- **File and Location:** [src/attendance_agent/vision/detector.py:116-126](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/src/attendance_agent/vision/detector.py#L116-L126)
- **Severity:** **Informational**
- **Actual Behavior:** If the MediaPipe model file is missing from `data/models/`, `FaceDetectorWrapper.__init__` attempts to download the weights from `https://storage.googleapis.com/...` via `urllib.request.urlretrieve`.
- **Why It Is Problematic:** While convenient for developers, the README advertises the system as "Operates 100% offline with zero cloud data transmission". In an air-gapped classroom, this network call will hang or timeout before raising `FileNotFoundError`.
- **Recommended Correction:** Document the automatic first-run model download in the README, or bundle the model explicitly in the repository release assets.
- **Dependencies and Risks:** Model file `blaze_face_short_range.task` (229 KB) is already checked into git under `data/models/`.

