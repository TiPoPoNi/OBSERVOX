# Changelog

All notable changes to **Multimodal Attendance & Engagement Agent (OBSERVOX)** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and adheres to [Semantic Versioning](https://semver.org/).

## [2.0.0] - 2026-12-07

### Added
- **SaaS-Style 11-Workspace Streamlit UI (`src/observox/ui/`)**: Redesigned `app.py` and workspace views (`Overview`, `Session Studio`, `Attendance Manager`, `Multimodal Analytics`, `AI Teaching Assistant`, `Session History`, `Reports & Exports`, `Research & MLOps`, `Settings`, `Privacy Center`, `System Diagnostics`) with accessible Light/Dark themes and URL query-parameter navigation (`?page=<slug>`).
- **Human-in-the-Loop Attendance Governance (`Migration v003`)**: Added `subject`, `is_demo`, `is_confirmed`, `confirmed_by`, `confirmed_at`, immutable `attendance_corrections` audit ledger, and persistent `app_settings` storage.
- **Privacy & Security Controls (`src/observox/privacy/`, `src/observox/utils/security.py`)**: Explicit consent verification (`enforce_sensor_consent`), chunked bounded uploads (`save_uploaded_file_chunked`), offline-first model guard (`allow_network_download=False`), log credential redaction, and demo vs. local session separation (`is_demo=1` vs `0`).
- **Developer & Verification Scripts (`scripts/`)**: Added `setup_models.py` (with SHA-256 verification), `generate_demo.py`, `verify_installation.py`, and refactored `run_all_benchmarks.py` to record real empirical benchmark measurements.
- **Portfolio & Architecture Documentation (`docs/`, `SECURITY.md`, `docs_site/`)**: Added 10 Mermaid architecture/ER/sequence/deployment diagrams, STRIDE threat model (`docs/THREAT_MODEL.md`), honest empirical benchmark report, and GitHub Pages showcase.

### Fixed
- Fixed critical `app.py` startup crash caused by positional `Path` passed to `setup_logger` instead of `log_file=...`.
- Fixed latent undefined type imports (`datetime`, `Tuple`, `Any`, `List`) across repositories, audio features, tracker, and end-to-end tests.
- Fixed HTML report escaping (`html.escape`) in `observox.analytics.reporting` and eliminated hardcoded fallback metrics in the UI and master benchmark aggregator.

## [1.0.0] - Initial Baseline
- Core local vision presence tracking (`src/attendance_agent/`), audio VAD analysis, multimodal synchronization, rule-based teaching recommendations, FastAPI backend routes, and initial SQLite schema migrations (`v001`–`v002`).
