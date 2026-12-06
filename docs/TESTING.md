# OBSERVOX AUTOMATED TESTING & QUALITY ASSURANCE SPECIFICATION (PHASE 11)

## 1. Executive Summary & Testing Hierarchy

OBSERVOX enforces a comprehensive, multi-tiered test pyramid designed to ensure deterministic reproducibility, computational robustness, memory safety, and pedagogical reliability. 

Every architectural layer—from raw camera/audio capture and signal sanitization to machine learning inference, context-aware rule evaluation, and relational database persistence—is covered by automated regression and integration suites.

```mermaid
flowchart TD
    subgraph Test Hierarchy
        E2E["End-to-End Pipeline Tests (test_pipeline_e2e.py)"]
        PERF["Performance & Bottleneck Profiling (benchmark_performance.py)"]
        CRIT["Critical Fault & Scenario Tests (test_critical_scenarios.py)"]
        API["REST API & Auth Suite (test_backend_api.py, test_security_privacy.py)"]
        DB["Database & Migration Suites (test_database_migrations.py, test_database_advanced.py)"]
        ML["MLOps & Intelligence Suites (test_intelligence.py, test_mlops.py)"]
        UNIT["Unit Test Foundation (Vision, Audio, Fusion, Agent, Analytics)"]
    end

    E2E --> CRIT
    CRIT --> API
    API --> DB
    DB --> ML
    ML --> UNIT
    E2E --> PERF
```

---

## 2. Test Suite Hierarchy & Module Mapping

| Test Category | Target Modules | Primary Test Files | Test Count | Key Invariants Verified |
|---|---|---|---|---|
| **Unit: Computer Vision** | `src/observox/vision/` | `tests/test_vision.py`, `tests/test_vision_advanced.py`, `tests/test_tracker.py` | 24 | Face detection bounding boxes, CLAHE lighting enhancement, ByteTrack 2-stage IoU matching, occlusion recovery, duplicate track suppression. |
| **Unit: Audio Processing** | `src/observox/audio/` | `tests/test_audio.py`, `tests/test_audio_advanced.py` | 18 | RMS energy calculation, Zero-Crossing Rate, Voice Activity Detection (VAD), silence detection, noise floor classification, signal sanitization. |
| **Unit: Multimodal Fusion** | `src/observox/fusion/` | `tests/test_fusion.py`, `tests/test_fusion_advanced.py` | 19 | Temporal window alignment, clock offset/drift compensation, Early/Late/Confidence-aware fusion scoring, modality agreement metrics. |
| **Unit: Machine Learning** | `src/observox/intelligence/` | `tests/test_intelligence.py` | 12 | Feature engineering pipeline, GroupKFold session splitting, Activity classifier (LR, RF, GB), Isolation Forest anomaly detector. |
| **Unit: MLOps Subsystem** | `src/observox/mlops/` | `tests/test_mlops.py` | 3 | Experiment run lifecycle, parameter/metric step logging, SHA-256 artifact hashing, ModelRegistry stage transitions, MLflowAdapter fallback. |
| **Unit: Agent & Analytics** | `src/observox/agent/`, `src/observox/analytics/` | `tests/test_agent_advanced.py`, `tests/test_recommendations.py`, `tests/test_analytics_advanced.py` | 28 | Context manager session types, cooldown timers, anti-fatigue suppression, longitudinal session-to-session trends, radar/timeline charting. |
| **Database & Migrations** | `src/observox/database/` | `tests/test_database.py`, `tests/test_database_migrations.py`, `tests/test_database_advanced.py` | 17 | SQLite WAL mode, foreign keys enabled, schema migrations v001/v002, bidirectional rollbacks, repository facade CRUD operations. |
| **REST API & Security** | `src/observox/api/`, `src/observox/auth/` | `tests/test_backend_api.py`, `tests/test_security_privacy.py` | 17 | Token authentication (PBKDF2/HMAC-SHA256), RBAC authorization, RFC 7807 error envelopes, filename sanitization, byte quotas, container sniffing. |
| **Critical Scenarios** | Full Application Stack | `tests/test_critical_scenarios.py` | 13 | 13 mission-critical failure scenarios (missing hardware, corrupted media, database failures, clock drift, thread concurrency). |
| **End-to-End Pipeline** | Full Application Lifecycle | `tests/test_pipeline_e2e.py` | 1 | Complete session simulation from ingestion to attendance, VAD, fusion, classification, recommendations, and CSV/JSON export. |
| **Legacy Compatibility** | `src/attendance_agent/` | `tests/test_attendance.py`, `tests/test_reports.py`, `tests/test_edge_cases.py` | 26 | 100% backward compatibility for pre-refactor APIs and schemas. |

---

## 3. Mission-Critical Failure Scenarios Matrix

The dedicated resilience test suite [`tests/test_critical_scenarios.py`](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/tests/test_critical_scenarios.py) rigorously validates the 13 required critical operational failure modes:

| Scenario | Simulated Condition | Expected Application Behavior | Test Function |
|---|---|---|---|
| **1. Missing Camera** | Device index 9999 or unavailable camera hardware | Fails gracefully, reports `is_opened() == False`, returns `None` frames without unhandled crash. | `test_missing_camera_device_handled` |
| **2. Missing Microphone** | Audio capture stream unavailable or 0-sample buffer | Analyzes zero-sample signal cleanly, returns 0 window count and 0.0 activity ratio. | `test_missing_audio_stream_fallback` |
| **3. Invalid Video** | 0-byte file, corrupt headers, or text disguised as `.mp4` | Pre-ingestion validation raises `ValidationError`; `VideoSource` safely fails to open. | `test_invalid_video_detection` |
| **4. Invalid Audio** | Signal containing `NaN`, `Inf`, or digital clipping ($\ge 1.0$) | `sanitize_audio()` replaces non-finite values, removes DC offset, and clamps to $[-1.0, 1.0]$. | `test_invalid_audio_nan_and_inf_sanitization` |
| **5. Corrupted Recordings** | Audio/video truncated abruptly mid-stream | Decoders process partial signal without infinite loop or hanging threads. | `test_corrupted_audio_truncated_mid_stream` |
| **6. Interrupted Sessions** | Process crash leaving session in `ACTIVE` state | Crash recovery identifies unclosed sessions and cleanly transitions them to `COMPLETED`. | `test_interrupted_session_recovery_lifecycle` |
| **7. Duplicate Sessions** | Attempting to create duplicate session with identical ID | Unique primary key constraint enforces data integrity by raising `sqlite3.IntegrityError`. | `test_duplicate_session_prevention` |
| **8. Empty Datasets** | Passing empty DataFrame or 0 feature samples to ML engine | Feature pipeline and classifiers raise informative `ValueError` instead of division by zero. | `test_empty_dataset_handling` |
| **9. Database Failures** | SQLite transaction failure during write operations | Atomic transaction rollback preserves database consistency without partial writes. | `test_database_transaction_rollback_on_failure` |
| **10. Long Recordings** | 3,600 consecutive windows (5 hours of continuous session) | Memory remains bounded ($O(1)$ RAM per window); all energy indices remain in $[0, 100]$. | `test_long_recording_memory_stability` |
| **11. Missing Modalities** | Video-only stream (audio disconnected) or audio-only (camera covered) | `MultimodalFusionEngine` dynamically reweights confidence without division by zero. | `test_missing_modality_degradation` |
| **12. Incorrect Timestamps** | Audio timestamps start at -1.5s (negative offset / clock drift) | `MultimodalSynchronizer` applies clock offset correction and aligns windows $\ge 0.0$s. | `test_incorrect_and_drifted_timestamps` |
| **13. Concurrent Operations** | 8 worker threads executing parallel writes/reads on SQLite | WAL mode and connection pooling prevent database lock timeouts and data corruption. | `test_concurrent_session_database_access` |

---

## 4. Test Execution Instructions

### 4.1 Running the Full Test Suite
```bash
# Execute entire test hierarchy with verbose summary
pytest -v

# Run with coverage report
pytest --cov=src/observox --cov-report=term-missing
```

### 4.2 Running Specific Test Tiers
```bash
# 1. Run Critical Scenarios Suite
pytest tests/test_critical_scenarios.py -v

# 2. Run End-to-End Pipeline Test
pytest tests/test_pipeline_e2e.py -v

# 3. Run MLOps & Experiment Tracking Tests
pytest tests/test_mlops.py -v

# 4. Run REST API & Security Tests
pytest tests/test_backend_api.py tests/test_security_privacy.py -v
```

---

## 5. Continuous Integration (GitHub Actions)

Two GitHub Actions workflows enforce quality standards on every push and pull request:
1. **`.github/workflows/ci.yml`**:
   - Ruff linting (`ruff check`)
   - Ruff format check (`ruff format --check`)
   - MyPy static type checking (`mypy src/observox`)
   - Full automated test suite execution on Ubuntu runner with system libraries (`ffmpeg`, `libgl1`, `portaudio19-dev`).
2. **`.github/workflows/security.yml`**:
   - `pip-audit` automated dependency vulnerability scanning against the PyPA advisory database.
   - Secret and credential leakage detection (verifies `.env` exclusion).
   - Docker container build and non-root execution verification (UID $\neq$ 0).

