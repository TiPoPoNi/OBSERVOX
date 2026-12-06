# OBSERVOX v2.0.0 — Master Implementation Plan

**Branch:** `upgrade/v2.0.0` (preserving `main` at `025206b`)

## Execution Roadmap

1. **Git Baseline & Project Metadata (Phases 2–3):**
   - Commit clean pre-upgrade snapshot on `upgrade/v2.0.0` (`chore: establish project upgrade baseline`).
   - Normalize `.env.example`, `src/observox/config/settings.py`, `docker-compose.yml`, and `.gitignore` (ensuring `OBSERVOX_*` aliases work cleanly and runtime artifacts/DBs stay ignored).
   - Add `pyproject.toml` and `requirements-dev.txt` matching verified dependencies and tooling (`ruff`, `pytest-cov`, `pip-audit`).

2. **Backend, Engine & Security Hardening (Phases 5–8):**
   - Fix `app.py` startup logger crash (`setup_logger` kwargs) and `SessionRepository.close_session` `datetime` import (`F821`).
   - Fix undefined type hints (`F821`) and unused variables/lint defects (`F841`, `F401`) across `src/` and `tests/`.
   - Make `FaceDetectorWrapper` strictly offline by default (`allow_network_download=False`), moving model download helper to `scripts/setup_models.py`.
   - Implement Migration `v003_v2_upgrades.py`:
     - Add `is_demo` and `subject` columns on `sessions` to enforce synthetic-vs-private isolation.
     - Add `attendance_corrections` table + repository methods recording teacher overrides/confirmations with immutable audit history.
     - Add `app_settings` table for persisted configuration & Reset-to-Defaults support.
   - Stream uploaded media safely in chunked I/O (`shutil.copyfileobj`) and enforce size check via `uploaded_file.size` before buffering.
   - Create root `SECURITY.md`, upgrade `docs/PRIVACY.md`, and author `docs/THREAT_MODEL.md`.

3. **SaaS-Style UI/UX Upgrade (Phase 4):**
   - Implement sidebar workspace navigation covering all 10 workspaces:
     1. **Overview Dashboard** (`01-dashboard-overview.png`) — readiness indicators, attendance trend, privacy status, demo isolation.
     2. **Session Studio** (`02-session-studio.png`, `03-synthetic-session.png`) — subject/type selector, local audio + video upload + synthetic simulation + consent-gated webcam, Start/Pause/Resume/Stop, chunked upload, quality indicators.
     3. **Attendance Manager** (`04-attendance-manager.png`) — CSV roster import, pending confirmation queue, explicit Teacher Confirmation (`Confirmed Present`, `Excused`, `Absent`), manual correction workflow & history table, search/filter, CSV/JSON export.
     4. **Multimodal Analytics** (`05-multimodal-analytics.png`) — window resolution selector, missing-modality indicators, quality warnings, interactive charts, clear epistemic notice.
     5. **AI Teaching Assistant** (`06-ai-recommendations.png`) — dedicated view with priority filters, observable evidence, data quality badge, rule transparency, limitations, feedback logging.
     6. **Session History** (`07-session-history.png`) — date/subject filters, longitudinal trend charts, two-session comparison (`compare_sessions`), drill-down, deletion with confirmation.
     7. **Reports & Exports** (`08-reports-and-exports.png`) — live printable HTML report preview/download, CSV, JSON, timestamped exports.
     8. **Settings** (`09-settings.png`) — reactive thresholds, audio SR, camera index, fusion weight validation, synthetic demo toggle, Reset to Defaults.
     9. **Privacy Center** (`10-privacy-center.png`) — biometric isolation dashboard, retention window controls, demo vs private data separation, purge/deletion confirmation.
     10. **System Diagnostics** (`11-system-diagnostics.png`) — Python/env versions, dependency readiness, DB WAL health & query ping, MediaPipe & ML model verification, FFmpeg/camera/mic probes, troubleshooting guide.
     - **Research & MLOps (Preserved)** — dynamically bound to real `models/model_metadata.json`, `evaluation_report.json`, and `activity_classifier.joblib` (zero hardcoded placeholder metrics).

4. **Benchmarks, Testing & Quality Gate (Phases 7 & 9):**
   - Fix `scripts/run_all_benchmarks.py` so every metric is genuinely computed, never hardcoded; run full benchmarks and document hardware/sample/methodology/results in `docs/benchmarks/BENCHMARK_RESULTS.md`.
   - Expand tests: add `tests/test_ui_app.py` (Streamlit `AppTest` testing all pages & interactions), `tests/test_scripts_smoke.py`, attendance correction & v3 migration tests, and privacy isolation regression tests. Target >=85% coverage of core business logic.
   - Run full `pytest --cov`, `ruff check`, `pip-audit`, and record actual results in `docs/TEST_REPORT.md`.

5. **Architecture Diagrams & Real Screenshots (Phases 10–11):**
   - Create all 10 Mermaid `.mmd` diagrams in `docs/architecture/` and update `docs/ARCHITECTURE.md` to match the final codebase.
   - Launch Streamlit locally, verify & test interactively via Antigravity Browser Agent, capture genuine `1440x900` screenshots `01-dashboard-overview.png` through `11-system-diagnostics.png` under `assets/screenshots/` (and mobile/demo media under `assets/demo/` if supported).

6. **GitHub Polish, CI/CD, Deployment & Final Docs (Phases 12–18):**
   - Complete `.github/workflows/docker.yml`, `ISSUE_TEMPLATE/`, `pull_request_template.md`, `CHANGELOG.md`, `docs_site/` (optional static GitHub Pages showcase).
   - Upgrade root `README.md` cleanly with genuine screenshots, verified test/benchmark numbers, and correct repository URLs.
   - Write `docs/INTERVIEW_GUIDE.md` and `docs/FINAL_DELIVERY_REPORT.md`.
   - Run full Phase 16 final verification and present release readiness / push / deploy approval status honestly.
