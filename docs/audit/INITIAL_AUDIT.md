# OBSERVOX v2.0.0 — Initial Comprehensive Repository Audit

**Audit Date:** December 7, 2026  
**Repository:** `https://github.com/TiPoPoNi/multimodal-attendance-agent`  
**Stable Baseline Branch:** `main` (`025206b`)  
**Development Branch:** `upgrade/v2.0.0`  
**Audit Scope:** Full inspection across architecture, code quality, features, dependencies, database, security, privacy, UI/UX, tests, performance, documentation, deployment readiness, and Git working tree.

---

## 1. Executive Audit Summary

The repository began at `main` (`025206b`, v1.0.0 under `src/attendance_agent/`) and currently contains extensive in-progress upgrades in the working tree under `src/observox/` paired with backward-compatibility shims in `src/attendance_agent/`.

Executing the baseline automated test suite, static analyzers (`ruff`, `pip-audit`), CLI scripts, and a Streamlit `AppTest` smoke run revealed **several critical and high-priority defects** in the current working tree alongside **product gaps relative to the v2.0.0 release specification**:

1. **`app.py` fails to start (`AttributeError`):** Calling `setup_logger("observox.app", config.storage.log_dir / "observox.log")` passes a `Path` as positional argument `log_level`, crashing Streamlit immediately on launch.
2. **Latent `NameError` in `SessionRepository.close_session()`:** `datetime` is referenced on line 181 of `src/observox/database/repositories/session.py` without an active import in that scope.
3. **Uncommitted working tree on `main`:** All intermediate upgrades (`src/observox/`, `tests/`, `docs/`) were sitting uncommitted on `main` instead of a release branch (`upgrade/v2.0.0`).
4. **Hardcoded/stale metrics & unaligned environment keys:**
   - `src/observox/ui/views/research.py` queries mismatched JSON keys (`f1_macro`, `roc_auc_ovr`) and falls back to hardcoded placeholders (`0.94`, `0.98`, `[0.245, ...]`) instead of actual model metadata (`models/model_metadata.json`, `models/evaluation_report.json`).
   - `.env.example` and `docker-compose.yml` use `OBSERVOX_ENV`, `OBSERVOX_DATABASE_PATH`, and `SECRET_KEY`, whereas `src/observox/config/settings.py` reads `APP_ENV`, `DATABASE_PATH`, and `AUTH_SECRET_KEY`.
   - `docs/BENCHMARKS.md` and `docs/DEMONSTRATION.md` cite stale numbers not matching `benchmark_ml_results.json` and `benchmark_performance_report.json`.
5. **Non-functional settings controls & unbuffered video upload:** `camera_index`, `audio_sample_rate`, and anomaly strategy selectors in `views/settings.py` are unused (`F841`), and `views/session.py` loads entire uploaded video bytes into RAM before temp write.
6. **UI/UX v2.0.0 Feature Gaps:** Missing sidebar navigation, missing **Session History** comparison UI (`longitudinal.py` is unexposed), missing **System Diagnostics** page, incomplete **Attendance Manager** (missing CSV roster import, teacher-confirmed attendance status distinction, manual correction history, search/filtering), missing dedicated **AI Teaching Assistant** view, and zero captured real UI screenshots (`assets/screenshots/` does not exist).

---

## 2. Prioritized Findings Registry

| ID | Category | Finding Description | Location | Severity |
| :--- | :--- | :--- | :--- | :--- |
| **AUD-V2-01** | Runtime Crash | `setup_logger()` receives `WindowsPath` as `log_level`, raising `AttributeError: 'WindowsPath' object has no attribute 'upper'` on Streamlit launch. | `app.py:61`, `logging_config.py:59` | **Critical** |
| **AUD-V2-02** | Latent Bug | `datetime` undefined in `SessionRepository.close_session()` when `duration_seconds is None` (`F821`). | `src/observox/database/repositories/session.py:181` | **Critical** |
| **AUD-V2-03** | Git Workflow | Uncommitted working tree changes spanning 22 modified files and 40+ untracked items resting on `main` rather than `upgrade/v2.0.0`. | Git working tree | **Critical** |
| **AUD-V2-04** | Epistemic / Integrity | Hardcoded fallback metrics (`0.94`, `0.98`, feature importances `[0.245, ...]`, `"88"`) and stale benchmark numbers in `research.py`, `overview.py`, `docs/BENCHMARKS.md`, `docs/DEMONSTRATION.md`. | `views/research.py:53-56,155-169`, `views/overview.py:85`, `scripts/run_all_benchmarks.py` | **High** |
| **AUD-V2-05** | Configuration | Env variable mismatch between `.env.example`/`docker-compose.yml` (`OBSERVOX_DATABASE_PATH`, `OBSERVOX_ENV`, `SECRET_KEY`, `models/`) and `settings.py` (`DATABASE_PATH`, `APP_ENV`, `AUTH_SECRET_KEY`, `data/models/`). | `.env.example`, `docker-compose.yml`, `settings.py` | **High** |
| **AUD-V2-06** | Privacy / Offline | `FaceDetectorWrapper` silently attempts `urllib.request.urlretrieve` to Google Cloud Storage if model missing, contradicting strict offline default. | `src/observox/vision/detector.py:57-64` | **High** |
| **AUD-V2-07** | UI/UX & Product | Missing required v2.0.0 UI sections & workflows: Sidebar nav, Attendance confirmation/correction history/CSV import, Session History comparison, printable HTML preview, dedicated Assistant, Privacy Center, System Diagnostics. | `app.py`, `src/observox/ui/views/` | **High** |
| **AUD-V2-08** | Testing / Verification | Zero Streamlit `AppTest` UI tests (`ui/views/*` at 0% coverage); zero real application screenshots captured under `assets/screenshots/`. | `tests/`, `assets/` | **High** |
| **AUD-V2-09** | Security / Resource | `views/session.py:253` calls `uploaded_video.read()` loading entire video into memory prior to size check; CSV roster import missing; `SECURITY.md` missing at root. | `views/session.py`, root directory | **Medium** |
| **AUD-V2-10** | Settings / UX | `cam_idx`, `target_sr`, `sel_anom` in `views/settings.py` unused; missing "Reset to Defaults" control; no validation feedback if fusion weights sum to zero. | `src/observox/ui/views/settings.py` | **Medium** |
| **AUD-V2-11** | Static Analysis | Missing runtime type imports (`Tuple` in `audio/features.py:102`, `Any` in `vision/tracker.py:379`, `List` in `tests/test_pipeline_e2e.py:132`), unused variables/imports (`F401`, `F841`), missing `pyproject.toml`. | Multiple files | **Medium** |
| **AUD-V2-12** | Repo Hygiene | Runtime DB/logs (`data/sessions/attendance.db`, `agent.log`) and placeholder URLs (`your-org/observox`) present in docs; `CHANGELOG.md`, issue/PR templates, `docs/THREAT_MODEL.md`, `docs/architecture/*.mmd` missing. | `README.md`, `.gitignore`, `docs/` | **Low** |

---

## 3. Domain-by-Domain Audit Notes

### 3.1 Architecture & Dependencies
- Layered package `src/observox/` is well structured (`core`, `config`, `database`, `vision`, `audio`, `fusion`, `agent`, `intelligence`, `analytics`, `services`, `api`, `auth`, `mlops`, `ui`, `utils`).
- Backward compatibility is preserved cleanly via shims in `src/attendance_agent/`.
- `pip-audit -r requirements.txt` reports **0 known vulnerabilities**.
- No `pyproject.toml` or `requirements-dev.txt` exists for tooling standardization (`ruff`, `pytest-cov`, `pip-audit`).

### 3.2 Computer Vision & Audio Processing
- Vision (`detector.py`, `tracker.py`, `presence.py`, `confidence.py`) implements MediaPipe Tasks FaceDetector, ByteTrack-style two-stage IoU matching, CLAHE low-light enhancement, Laplacian blur checks, and presence duration rules with 83%–95% test coverage.
- Audio (`capture.py`, `analyzer.py`, `vad.py`, `features.py`, `preprocessing.py`, `quality.py`, `discussion.py`) handles resampling, stereo-to-mono, RMS/ZCR, spectral centroid, adaptive noise floor VAD, and clipping checks. `audio/capture.py::extract_audio_from_video` works with `ffmpeg`, though `ffmpeg` is not installed on the current Windows audit host (must fail gracefully and be surfaced cleanly in System Diagnostics).

### 3.3 Database & Security
- `SQLiteEngine` configures `PRAGMA foreign_keys = ON` and `PRAGMA journal_mode = WAL` with parameterized SQL throughout (`SessionRepository`, `AttendanceRepository`, `ObservationRepository`, `AuditRepository`, `FeedbackRepository`, `ModelRepository`, `UserRepository`).
- Missing tables for v2.0.0: `attendance_corrections` (audit history of teacher overrides/confirmations), persisted `app_settings`, and explicit `is_demo` session isolation column.
- `observox.utils.security` implements filename sanitization, Windows reserved-name neutralization, magic-byte validation, byte limits, and `SecretRedactingFormatter` in `logging_config.py`.

### 3.4 UI/UX & Deployment
- Windows Defender / Smart App Control blocks unsigned `.venv\Scripts\python.exe` shims inside the OneDrive project directory; signed Python `3.11.15` invoking `.venv\Lib\site-packages` runs all tests and Streamlit cleanly. Must document interpreter invocation note without weakening host security.
- `Dockerfile` (non-root user `10001:10001`), `docker-compose.yml`, and `.github/workflows/{ci,security}.yml` exist; missing standalone `docker.yml` verification workflow and consistent `.env` variable alignment.
