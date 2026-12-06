# OBSERVOX — Architecture Documentation

**Status:** Approved & Implemented (Phase 1 Refactoring)  
**Version:** 2.0.0  
**Architect:** Principal Python Software Architect  
**Date:** November 2026  

---

## 1. System Overview

OBSERVOX is a privacy-first, multimodal classroom observation and attendance assistance system. It analyzes local video and audio feeds to provide:
1. **Anonymous Spatial Tracking & Presence Attendance:** Non-biometric face detection and tracking that maps temporary spatial tracks to course rosters without facial recognition models or biometric databases.
2. **Acoustic Activity Analysis:** Passive ambient sound processing computing RMS energy, Zero-Crossing Rate (ZCR), and noise level classification across standardized analysis windows.
3. **Multimodal Signal Fusion:** Time-synchronized fusion combining visual presence coverage, acoustic speech proxies, and physical movement into an explainable 0–100 classroom activity proxy score.
4. **Pedagogical Decision Support Agent:** Deterministic, transparent rule-based guidance offering contextual suggestions (e.g., prompting quiet classrooms, acknowledging collaboration, addressing ambient noise spikes) without evaluative student judgments.

The system is designed to run entirely locally with zero cloud dependencies and zero video frame persistence.

---

## 2. Target Layered Architecture

OBSERVOX follows a clean 5-tier layered architecture:

```
┌─────────────────────────────────────────────────────────────────┐
│                     1. Presentation Layer                       │
│  app.py (Streamlit Layout Controller)                           │
│  ├── ui/views/      (Overview, Session, Attendance, Analytics,  │
│  │                   Suggestions, Reports, Settings)            │
│  ├── ui/components/ (Header, Sidebar, Charts, Selectors)        │
│  └── ui/styles/     (Theme constants, Brand CSS/HTML)           │
└────────────────────────────────┬────────────────────────────────┘
                                 │
┌────────────────────────────────▼────────────────────────────────┐
│                     2. Service Layer (Orchestration)            │
│  services/                                                      │
│  ├── session_service.py     (Lifecycle: Start/Pause/Resume/End) │
│  ├── processing_service.py  (Multimodal Pipeline Coordinator)   │
│  └── export_service.py      (Multi-section CSV Report Generator)│
└────────┬───────────────────────┬───────────────────────┬────────┘
         │                       │                       │
┌────────▼──────────────┐ ┌──────▼──────────────┐ ┌──────▼────────┐
│ 3. Processing Engines │ │ 3. Processing       │ │ 3. Analytics  │
│ vision/               │ │ fusion/             │ │ analytics/    │
│  ├── detector.py      │ │  ├── synchronizer.py│ │  ├── session_ │
│  ├── tracker.py       │ │  ├── feature_fusion │ │      analytics│
│  ├── presence.py      │ │  └── confidence_    │ │  ├── trends.py│
│  └── confidence.py    │ │      fusion.py      │ │  └── reporting│
│ audio/                │ │ agent/              │ └───────────────┘
│  ├── preprocessing.py │ │  ├── recommendation_│
│  ├── vad.py           │ │  │   engine.py      │
│  ├── features.py      │ │  ├── rules.py       │
│  └── analyzer.py      │ │  └── context_mgr.py │
└────────┬──────────────┘ └──────┬──────────────┘
         │                       │
┌────────▼───────────────────────▼────────────────────────────────┐
│                     4. Persistence Layer                        │
│  database/                                                      │
│  ├── connection.py  (Transactional Context & WAL Configuration) │
│  ├── models.py      (DDL Statements & Schema Migration Logic)   │
│  └── repository.py  (Entity Repositories & DatabaseManager)     │
└────────────────────────────────┬────────────────────────────────┘
                                 │
┌────────────────────────────────▼────────────────────────────────┐
│                     5. Cross-Cutting Core & Config              │
│  config/   (Settings, Typed Sub-configs, Dynamic Overrides)     │
│  core/     (Schemas, Domain Interfaces, Exceptions, Events)     │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. Directory Layout

The physical code layout under `src/` is structured as follows:

```text
src/
├── observox/
│   ├── __init__.py
│   ├── config/
│   │   ├── __init__.py
│   │   ├── settings.py             # Typed dataclasses & runtime with_overrides()
│   │   └── logging_config.py       # Structured logging setup
│   ├── core/
│   │   ├── __init__.py
│   │   ├── exceptions/             # ObservoxError and domain-specific hierarchy
│   │   ├── schemas/                # Pure typed dataclasses and status enums
│   │   ├── interfaces/             # Abstract Base Classes (IFaceDetector, etc.)
│   │   └── events/                 # Domain events for reactive workflows
│   ├── vision/
│   │   ├── detector.py             # MediaPipe BlazeFace short-range wrapper
│   │   ├── tracker.py              # Anonymous bounding box IoU tracker
│   │   ├── presence.py             # Interval-based attendance evaluator
│   │   ├── confidence.py           # Frame illumination & confidence checks
│   │   └── capture.py              # OpenCV DirectShow video capture & annotation
│   ├── audio/
│   │   ├── preprocessing.py        # Stereo to mono conversion
│   │   ├── features.py             # RMS energy, ZCR, noise classification
│   │   ├── vad.py                  # Voice Activity Detection heuristics
│   │   ├── capture.py              # AudioSourceLoader & video audio extraction
│   │   └── analyzer.py             # Sliding window acoustic analyzer
│   ├── fusion/
│   │   ├── synchronizer.py         # Temporal visual-acoustic window alignment
│   │   ├── feature_fusion.py       # Weighted multimodal proxy score engine
│   │   └── confidence_fusion.py    # Modality confidence & dynamic re-weighting
│   ├── agent/
│   │   ├── rules.py                # 6 transparent pedagogical heuristic rules
│   │   ├── context_manager.py      # Recommendation sliding context & cooldowns
│   │   ├── feedback.py             # Teacher feedback recording
│   │   └── recommendation_engine.py# Decision support recommendation engine
│   ├── analytics/
│   │   ├── session_analytics.py    # Consolidated session summary generator
│   │   ├── trends.py               # Aggregated database overview queries
│   │   └── reporting.py            # Synthetic demo generator & timeline exports
│   ├── database/
│   │   ├── connection.py           # WAL-mode transactional context manager
│   │   ├── models.py               # DDL schema definitions and init_db
│   │   └── repository.py           # Dedicated entity repositories & facade
│   ├── services/
│   │   ├── session_service.py      # Session lifecycle & roster mapping
│   │   ├── processing_service.py   # Multimodal offline pipeline coordinator
│   │   └── export_service.py       # Multi-section structured report generator
│   └── ui/
│       ├── styles/theme.py         # Styling tokens, colors, CSS, brand HTML
│       ├── components/             # Reusable UI components (header, sidebar, charts)
│       └── views/                  # 7 primary application views
│
└── attendance_agent/               # Backward-compatibility re-export shims
    ├── __init__.py
    ├── config.py                   # Re-exports observox.config.settings
    ├── models.py                   # Re-exports observox.core.schemas
    ├── storage/                    # Re-exports observox.database
    ├── vision/                     # Re-exports observox.vision
    ├── audio/                      # Re-exports observox.audio
    ├── fusion/                     # Re-exports observox.fusion
    ├── agent/                      # Re-exports observox.agent
    ├── analytics/                  # Re-exports observox.analytics
    └── utils/                      # Re-exports observox.config.logging_config
```

---

## 4. Key Design Principles & Architectural Patterns

### 4.1. Separation of Concerns
- **UI Decoupling:** Presentation views (`observox.ui.views.*`) do not perform image processing, audio math, or raw SQL queries directly. They delegate to `SessionService`, `ProcessingService`, and `ExportService`.
- **Processing Independence:** Vision, audio, fusion, and agent engines do not import `streamlit` or rely on UI state. They accept primitive NumPy arrays, typed schemas, or configuration objects, making them 100% testable in headless CLI and CI environments.

### 4.2. Repository Pattern & Connection Lifecycle
- Database access is partitioned into dedicated domain repositories (`SessionRepository`, `AttendanceRepository`, `TrackingRepository`, `AudioRepository`, `FusionRepository`, `RecommendationRepository`).
- A unified `DatabaseManager` acts as a facade, providing both high-level convenience and access to individual repositories.
- All connections utilize `observox.database.connection.get_connection()`, which guarantees:
  - `PRAGMA foreign_keys = ON;`
  - `PRAGMA journal_mode = WAL;` (Write-Ahead Logging for high-concurrency read/write operations)
  - Automatic commits on normal exit and rollbacks on exceptions.

### 4.3. Pipeline Coordination via ProcessingService
- Addresses the primary architectural gap identified in Phase 0 (AUD-02): previously, recorded video sessions extracted tracking bounding boxes but omitted audio extraction, synchronization, fusion scoring, and recommendation persistence.
- `ProcessingService.process_offline_pipeline()` coordinates:
  1. Extracting audio track from video files using `moviepy`/`librosa` (or synthesizing realistic speech if video has no audio track).
  2. Windowed acoustic feature extraction via `AudioAnalyzer`.
  3. Visual tracking event discretization and bounding box motion computation.
  4. Temporal alignment via `MultimodalSynchronizer`.
  5. Weighted proxy score calculation via `MultimodalFusionEngine`.
  6. Contextual recommendation evaluation via `TeachingRecommendationEngine`.
  7. Atomic persistence across attendance, audio, fusion, and recommendation database tables.

### 4.4. Backward Compatibility Shims
- The legacy package namespace `attendance_agent` is preserved as a set of non-breaking re-export modules. Existing scripts, notebooks, and legacy tests continue to function without modification.

---

## 5. Security and Privacy Guarantees

1. **Zero Biometric Facial Recognition:** No face embeddings (e.g., FaceNet, dlib, ArcFace) or identity comparisons are performed. Faces are processed as anonymous bounding boxes only.
2. **Ephemeral Frame Lifecycle:** Video frames captured from webcam or uploaded video are immediately discarded after bounding box extraction. No raw video files or images are stored in the database.
3. **Local-First Processing:** No media, telemetry, or analytics leave the host machine. All processing is 100% offline.
4. **Parameterized Persistence:** All SQLite operations strictly use parameterized queries (`?`), preventing SQL injection.

