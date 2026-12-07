# Technical Debt & Code Quality Audit: OBSERVOX

**Project:** Multimodal Attendance & Engagement Agent  
**Auditor:** Senior Software Architect & Code Quality Auditor  
**Date:** November 2026  
**Document:** `docs/audit/TECHNICAL_DEBT.md`

---

## 1. Executive Summary

This document categorizes, quantifies, and ranks all identified code smells, architectural anti-patterns, maintenance bottlenecks, and performance liabilities across the OBSERVOX codebase.

While the core math and logic in `src/attendance_agent/` are well-structured, the presentation and integration layer (`app.py`) exhibits significant technical debt, characterized by **monolithic god-module architecture**, **tight coupling between UI and storage**, **duplicate simulation logic**, **dead code and unused imports**, and **blocking execution loops**.

---

## 2. Technical Debt Itemized Registry

| ID | Category | Summary | File & Location | Severity | Effort | Impact |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: |
| **DEBT-01** | Defect / Runtime | Dictionary key mismatch (`frame_count` vs `total_frames`) causing crash on video upload | `app.py:469-471` | **Critical** | Low | High |
| **DEBT-02** | Architecture | Unwired multimodal pipeline in UI (Audio, Fusion, Advice missing during real sessions) | `app.py:322-360, 473-513` | **Critical** | Medium | High |
| **DEBT-03** | Architecture | Monolithic presentation layer (1,086 lines) handling UI, capture loops, DB, and charting | `app.py` | **High** | Medium | High |
| **DEBT-04** | Code Smell | Hardcoded session ID causing SQLite crash on repeat execution | `scripts/demo_recommendations.py:69` | **High** | Low | Medium |
| **DEBT-05** | Usability / Logic | Non-functional cosmetic settings sliders in Section 7 | `app.py:993-1027` | **Medium** | Low | Medium |
| **DEBT-06** | Test Quality | Silent parameter name mismatch in edge-case audio test | `tests/test_edge_cases.py:134` | **Medium** | Low | Medium |
| **DEBT-07** | Performance | Synchronous video processing loop blocking Streamlit execution thread | `app.py:479-512, 537-553` | **Medium** | Medium | Medium |
| **DEBT-08** | Code Duplication | Duplicated synthetic simulation geometry and canvas painting | `app.py:397-426` vs `scripts/demo_vision.py:48-84` | **Medium** | Low | Low |
| **DEBT-09** | Dead Code | 14 unused imports and uninstantiated engine classes in main entry point | `app.py:10-59` | **Low** | Low | Low |
| **DEBT-10** | Resource Handling| Insecure full-file in-memory read on video upload | `app.py:461-463` | **Low** | Low | Medium |
| **DEBT-11** | Robustness | Potential Windows OS file lock on temporary video unlink | `app.py:516-517` | **Low** | Low | Low |
| **DEBT-12** | Robustness | Unhandled `None` duration formatting crash risk | `app.py:902-903` | **Low** | Low | Low |

---

## 3. In-Depth Technical Debt Analysis

### 3.1 Architecture: Monolithic Single-File Presentation (`app.py`)
- **Location:** [app.py](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/app.py) (1,086 lines, 47.4 KB)
- **Problem:**
  `app.py` acts as a "God Component". It directly imports OpenCV, NumPy, Pandas, Plotly, MediaPipe wrappers, audio loaders, SQLite databases, and all domain models. It contains:
  - Header and sidebar layout
  - Dashboard analytics
  - Video capture loops and camera frame decoding
  - Interactive forms for roster mapping
  - Plotly visualization generation
  - Pedagogical card rendering
  - CSV report generation
  - Settings sliders
- **Why It Is Problematic:**
  1. Any syntax or runtime error in one section breaks the entire application.
  2. Testing UI behavior programmatically is nearly impossible without running the full 1,086-line script.
  3. Merge conflicts occur constantly when multiple features are developed in parallel.
- **Remediation Strategy:**
  Refactor `app.py` into a thin tab controller delegating to a modular view package:
  ```text
  src/attendance_agent/ui/
  ├── __init__.py
  ├── components/
  │   ├── header.py
  │   ├── sidebar.py
  │   └── charts.py
  └── views/
      ├── overview.py
      ├── session.py
      ├── attendance.py
      ├── analytics.py
      ├── suggestions.py
      ├── reports.py
      └── settings.py
  ```

---

### 3.2 Performance & Concurrency: Blocking Execution Loops in Streamlit
- **Location:** [app.py:479-512](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/app.py#L479-L512) and [app.py:537-553](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/app.py#L537-L553)
- **Problem:**
  The video decoding loops run synchronously inside Streamlit's main request thread:
  ```python
  while frame_idx < max_frames:
      ret, frame = vsource.read_frame()
      ...
      annotated = annotate_frame(frame, result, ...)
      video_placeholder.image(annotated, ...)
  ```
- **Why It Is Problematic:**
  1. **Thread Starvation:** Streamlit's Tornado web server thread is held hostage for the duration of the video loop. The user cannot navigate to other tabs, cancel the processing, or adjust controls while processing is active.
  2. **WebSocket Keepalive Timeouts:** If a frame takes longer than expected to process (e.g. high-resolution video decode), Streamlit's WebSocket connection between the browser and server can drop.
- **Remediation Strategy:**
  Decouple video processing into a background worker or process frames in smaller generator batches yielding control back to the event loop.

---

### 3.3 Code Duplication: Synthetic Simulation Generators
- **Locations:**
  - `app.py:397-426` (simulated multi-participant stream)
  - `scripts/demo_vision.py:48-84` (simulated classroom video)
  - `src/attendance_agent/analytics/reports.py:174-290` (synthetic student lecture generator)
- **Problem:**
  The logic for generating synthetic participant trajectories (Alice sine wave motion, Bob center desk, Charlie temporary occlusion) is copy-pasted across `app.py` and `scripts/demo_vision.py`.
- **Why It Is Problematic:**
  Changes to the simulation rules or tracking thresholds require updating code in multiple disparate locations.
- **Remediation Strategy:**
  Consolidate synthetic frame and scenario generation into a shared utility class `src/attendance_agent/utils/simulation.py`.

---

### 3.4 Dead Code & Unused Imports
- **Location:** [app.py:10-59](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/app.py#L10-L59)
- **Problem:**
  `app.py` imports 14 symbols that are never called:
  - `import json`
  - `import plotly.express as px`
  - `from attendance_agent.agent.recommendations import PRIORITY_RANK, TeachingRecommendationEngine`
  - `from attendance_agent.analytics.reports import export_timeline_csv`
  - `from attendance_agent.audio.analyzer import AudioAnalysisReport, AudioAnalyzer`
  - `from attendance_agent.audio.capture import AudioSourceLoader`
  - `from attendance_agent.fusion.scoring import MultimodalFusionEngine, SessionActivityReport, WindowActivityScore`
  - `from attendance_agent.fusion.synchronizer import MultimodalSynchronizer`
  - `from attendance_agent.utils.logger import get_logger`
  - `from attendance_agent.vision.tracker import TrackingFrameResult`
- **Location:** [src/attendance_agent/agent/recommendations.py:12](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/src/attendance_agent/agent/recommendations.py#L12)
  - `import uuid` is unused.
- **Location:** [scripts/demo_vision.py:11, 18, 22, 23](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/scripts/demo_vision.py)
  - `import time`, `import cv2`, `annotate_frame`, `FaceDetectorWrapper` are unused.

---

### 3.5 Database Layer: Oversized DatabaseManager (809 lines)
- **Location:** [src/attendance_agent/storage/database.py](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/src/attendance_agent/storage/database.py)
- **Problem:**
  `database.py` contains schema creation, index creation, migrations, connection management, session CRUD, participant mapping, attendance evaluation storage, batch tracking event persistence, batch audio metrics insertion, batch fusion score storage, and recommendation persistence.
- **Why It Is Problematic:**
  While well-written with parameterized queries, it represents a monolithic Data Access Object.
- **Remediation Strategy:**
  Split queries by domain entity into repository classes (e.g. `SessionRepository`, `AttendanceRepository`, `AnalyticsRepository`) or maintain `DatabaseManager` as a facade coordinating specialized table repositories.

---

### 3.6 Memory Consumption During Video Upload
- **Location:** [app.py:461-463](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/app.py#L461-L463)
- **Code:**
  ```python
  if uploaded_video:
      with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp_file:
          tmp_file.write(uploaded_video.read())
          temp_path = tmp_file.name
  ```
- **Problem:**
  `uploaded_video.read()` buffers the entire video payload into RAM at once. For an 800MB or 2GB recorded lecture, this causes memory spikes and potential process termination on constrained servers (Streamlit Cloud containers have a 1GB RAM limit).
- **Remediation Strategy:**
  Stream the buffer in 1MB chunks using `shutil.copyfileobj(uploaded_video, tmp_file)`.

