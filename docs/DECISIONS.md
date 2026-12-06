# OBSERVOX — Architectural Decision Records (ADRs)

This document records the architectural and engineering decisions established during **Phase 1: Architecture Refactoring**.

---

## ADR-001: Migration to Dedicated `observox` Domain Architecture with Clean Layering

### Status
Accepted & Implemented

### Context
In Phase 0, the codebase exhibited an oversized 1,086-line `app.py` combining Streamlit layout, session lifecycle state machines, OpenCV DirectShow capture, CSV serialization, and inline CSS. Business logic was tightly coupled to presentation, making automated UI testing impossible and hindering headless integration.

### Decision
Establish a dedicated `src/observox` package with clear separation of concerns across 5 distinct architectural layers:
1. **Presentation Layer (`observox.ui`)**: Streamlit views, components, charts, and styling tokens.
2. **Service Layer (`observox.services`)**: Orchestrates session lifecycles, end-to-end multimodal pipeline processing, and structured exports.
3. **Processing Engines (`observox.vision`, `observox.audio`, `observox.fusion`, `observox.agent`)**: Pure, headless computation modules independent of UI frameworks.
4. **Persistence Layer (`observox.database`)**: Entity repositories and transactional SQLite context manager.
5. **Cross-Cutting Core (`observox.core`, `observox.config`)**: Typed dataclasses, interfaces, domain exceptions, events, and centralized settings.

### Consequences
- **Positive:** UI modules are thin presentation views. Processing engines are directly testable via unit tests in sub-second times without launching a browser or Streamlit server.
- **Negative:** Additional directory structure and import paths; addressed via clear `__init__.py` module exports.

---

## ADR-002: Repository Pattern and Transactional Context Manager for SQLite

### Status
Accepted & Implemented

### Context
Phase 0 audit (AUD-07) revealed that raw SQL queries were scattered throughout a monolithic `DatabaseManager`, mixing session lifecycle queries, bounding box queries, audio metrics, and recommendations. Furthermore, database operations did not consistently enforce transactional rollback on error or WAL concurrency.

### Decision
1. Implement specialized entity repositories:
   - `SessionRepository`: Handles session CRUD, lifecycle status changes, and overview stats.
   - `AttendanceRepository`: Manages participant roster associations and attendance records.
   - `TrackingRepository`: Batch persistence and temporal queries for face bounding boxes.
   - `AudioRepository`: Batch persistence and queries for acoustic metrics.
   - `FusionRepository`: Windowed multimodal proxy scores.
   - `RecommendationRepository`: Contextual teaching suggestions and supporting metrics.
2. Maintain a `DatabaseManager` facade for backward compatibility and high-level orchestration.
3. Enforce `PRAGMA foreign_keys = ON;` and `PRAGMA journal_mode = WAL;` inside `observox.database.connection.get_connection()`.

### Consequences
- **Positive:** Clean single-responsibility classes, testable in isolation with SQLite in-memory or temporary files. High concurrency reads during active camera sessions without database locking errors.
- **Negative:** Slight overhead of maintaining repository classes alongside the facade; mitigated by standardizing method signatures.

---

## ADR-003: Service Layer Orchestration Resolving Pipeline Disconnect (AUD-02)

### Status
Accepted & Implemented

### Context
A critical finding from Phase 0 (AUD-02) was that while live and recorded video sessions extracted facial tracking bounding boxes, they never executed audio extraction, temporal synchronization, multimodal fusion, or pedagogical recommendation persistence during session finalization. Multimodal features were only exercised via synthetic demo buttons.

### Decision
Introduce `ProcessingService`:
- Coordinates the offline multimodal observation pipeline during session finalization.
- Automatically extracts the audio track from uploaded video files (or synthesizes representative lecture sound if the video is silent/lacks audio).
- Runs `AudioAnalyzer`, synchronizes time windows via `MultimodalSynchronizer`, computes 0–100 proxy scores via `MultimodalFusionEngine`, and executes `TeachingRecommendationEngine`.
- Atomically saves all generated records into SQLite.

### Consequences
- **Positive:** Closes the gap between recorded video uploads and multimodal analytics. Every finalized session now possesses complete attendance, acoustic, fusion, and recommendation records.
- **Negative:** Finalizing a session incurs a short processing duration (~1–3 seconds); communicated to the user with a Streamlit progress spinner.

---

## ADR-004: Backward-Compatibility Re-Export Shims in `attendance_agent`

### Status
Accepted & Implemented

### Context
The original codebase used the `attendance_agent` package name. Renaming or moving source files directly would break existing scripts (`scripts/demo_recommendations.py`, `scripts/evaluate_pipeline.py`), existing tests, and any external imports.

### Decision
Retain `src/attendance_agent` as a thin backward-compatibility shim layer. Every module (`config.py`, `models.py`, `storage/database.py`, `vision/*`, `audio/*`, `fusion/*`, `agent/*`, `analytics/*`, `utils/*`) re-exports symbols from `observox.*`.

### Consequences
- **Positive:** Zero regressions. All 70 existing legacy unit tests run and pass without changing a single import statement.
- **Negative:** Legacy directory retained; planned for eventual deprecation in version 3.0.0 after formal deprecation notices.

---

## ADR-005: Centralized Typed Configuration with Runtime UI Overrides

### Status
Accepted & Implemented

### Context
System thresholds (detection confidence, tracking IoU, audio RMS energy thresholds, fusion weights) were loaded once at startup. Adjustments made in the Streamlit Settings tab were lost on session state reset or failed to propagate reactively to underlying engines.

### Decision
1. Group configuration into typed frozen dataclasses (`StorageConfig`, `VisionConfig`, `AudioConfig`, `AttendanceConfig`, `FusionConfig`, `AgentConfig`, `AppConfig`).
2. Provide `AppConfig.with_overrides()` returning a cloned, immutable configuration instance with applied overrides.
3. Store the active configuration in `st.session_state["observox_config"]` so adjustments in the UI immediately govern subsequent processing passes.

### Consequences
- **Positive:** Type-safe configuration, predictable immutability, and full reactivity in the Streamlit application.
- **Negative:** None.

---

## ADR-006: Slim Declarative Entrypoint (`app.py`)

### Status
Accepted & Implemented

### Context
The original `app.py` was 1,086 lines of procedural code with embedded HTML/CSS, database logic, and pipeline processing.

### Decision
Refactor `app.py` to be a slim (< 80 lines) layout controller. It initializes configuration and database persistence, renders the header banner and sidebar, and delegates the 7 tabs to corresponding view controllers in `observox.ui.views`:
- Tab 1: `render_dashboard_overview`
- Tab 2: `render_session_section`
- Tab 3: `render_attendance_section`
- Tab 4: `render_analytics_section`
- Tab 5: `render_teaching_suggestions`
- Tab 6: `render_session_reports`
- Tab 7: `render_settings_section`

### Consequences
- **Positive:** Extreme readability, maintainability, and clean separation of concerns.
- **Negative:** None.

