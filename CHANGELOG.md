# Changelog

All notable changes to **Multimodal Attendance & Engagement Agent (OBSERVOX)** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and adheres to [Semantic Versioning](https://semver.org/).

## [2.0.0] - 2026-12-07

### Added
- **GitHub Pages Interactive Web App (`docs_site/`)**: Self-contained HTML/CSS/JS dashboard (`Clinical Slate` Light & `Night Studio` Dark themes) featuring a live synthetic session simulator, confidence-aware fusion scoring, SVG modality timelines, demo attendance confirmation & correction audit trail, verified benchmark explorer, architecture pipeline overview, and historical UI capture gallery.
- **GitHub Pages Automated Deployment (`.github/workflows/deploy-pages.yml`)**: Validates `docs_site/` via `pytest tests/test_docs_site.py`, packages the artifact cleanly, and deploys to `https://tipoponi.github.io/multimodal-attendance-agent/`.
- **Human-in-the-Loop Attendance Governance (`Migration v003`)**: Added `subject`, `is_demo`, `is_confirmed`, `confirmed_by`, `confirmed_at`, immutable `attendance_corrections` audit ledger, and persistent `app_settings` storage.
- **Privacy & Security Controls (`src/observox/privacy/`, `src/observox/utils/security.py`)**: Explicit consent verification (`enforce_sensor_consent`), chunked bounded uploads (`save_uploaded_file_chunked`), offline-first model guard (`allow_network_download=False`), log credential redaction, and demo vs. local session separation (`is_demo=1` vs `0`).
- **Developer & Verification Scripts (`scripts/`)**: Added `setup_models.py` (with SHA-256 verification), `generate_demo.py`, `verify_installation.py`, and refactored `run_all_benchmarks.py` to record real empirical benchmark measurements.
- **Portfolio & Architecture Documentation (`docs/`, `SECURITY.md`, `assets/screenshots/web/`)**: Added 10 Mermaid architecture/ER/sequence/deployment/CI diagrams, STRIDE threat model (`docs/THREAT_MODEL.md`), honest empirical benchmark report (`docs/benchmarks/BENCHMARK_RESULTS.md`), and website verification suite (`tests/test_docs_site.py`).

### Changed & Removed
- Removed Streamlit runtime interface (`app.py`, `.streamlit/`, `src/observox/ui/`, `tests/test_ui_app.py`, `tests/test_ui_components.py`, and the `streamlit` dependency) in favor of an exclusive GitHub Pages static frontend (`docs_site/`) paired cleanly with the FastAPI REST backend (`uvicorn observox.api.app:app`) and Python CLI/processing engine.
- Archived captured v2.0.0 Streamlit UI screenshots cleanly as historical references under `assets/screenshots/historical/`.

### Fixed
- Fixed latent undefined type imports (`datetime`, `Tuple`, `Any`, `List`) across repositories, audio features, tracker, and end-to-end tests.
- Fixed HTML report escaping (`html.escape`) in `observox.analytics.reporting` and eliminated hardcoded fallback metrics in the master benchmark aggregator.

## [1.0.0] - Initial Baseline
- Core local vision presence tracking (`src/attendance_agent/`), audio VAD analysis, multimodal synchronization, rule-based teaching recommendations, FastAPI backend routes, and initial SQLite schema migrations (`v001`–`v002`).
