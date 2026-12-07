# Multimodal Attendance & Engagement Agent (`OBSERVOX v2.0.0`)

<p align="center">
  <strong>An explainable, local-first multimodal classroom intelligence and teacher-assisted attendance platform.</strong>
</p>

<p align="center">
  <a href="https://github.com/TiPoPoNi/multimodal-attendance-agent/actions/workflows/ci.yml"><img src="https://github.com/TiPoPoNi/multimodal-attendance-agent/actions/workflows/ci.yml/badge.svg" alt="CI Quality Gate"></a>
  <a href="https://github.com/TiPoPoNi/multimodal-attendance-agent/actions/workflows/security.yml"><img src="https://github.com/TiPoPoNi/multimodal-attendance-agent/actions/workflows/security.yml/badge.svg" alt="Security Audit"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-blue.svg" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/license-MIT-green.svg" alt="MIT License">
  <img src="https://img.shields.io/badge/privacy-Zero%20Biometrics-059669.svg" alt="Zero Biometrics">
</p>

---

## Executive Overview

**OBSERVOX (`Multimodal Attendance & Engagement Agent`)** assists instructors and educational researchers by combining anonymous visual presence tracking, acoustic voice-activity analysis, confidence-aware multimodal fusion, and deterministic pedagogical pacing rules into a local-first analytics workspace.

> **Epistemic & Ethical Scope Notice:** OBSERVOX measures **observable physical classroom signals only** (anonymous face presence intervals, spatial motion levels, acoustic RMS energy, and turn-taking dynamics). It never generates facial embeddings or voiceprints, never identifies individuals across sessions, never grades or disciplines students, and never claims to measure internal psychological engagement, emotion, or comprehension. Instructors retain full authority over final attendance confirmations.

---

## Core Architectural Principles

1. **Zero Biometric Vectors:** Computer vision (`MediaPipe BlazeFace`) extracts relative bounding boxes `[x, y, w, h]` and detection confidences only. Transient track IDs (`#P_1`, `#P_2`) reset every session (`0` facial embeddings, `0` voiceprints).
2. **Human-in-the-Loop Attendance Verification:** Automated computer vision observations are recorded strictly as **Observed Presence Estimates**, separate from **Teacher-Confirmed Attendance**. Manual instructor overrides are logged immutably in `attendance_corrections`.
3. **Resilient Confidence-Aware Multimodal Fusion:** Synchronized 5-second windows dynamically reweight visual and audio evidence by per-channel signal quality (blur, low-light luminance, audio SNR dB, digital clipping), avoiding failure when one sensor drops out.
4. **Explainable Deterministic Recommendations:** Pedagogical pacing suggestions come from transparent rule evaluators grounded in measurable window evidence (`sustained_low_activity`, `increasing_noise`, `reduced_visual_presence`, `missing_modality`, turn-taking bursts).
5. **Strict Local vs. Demo Isolation (`is_demo`):** Synthetic demo fixtures (`is_demo=1`) used for onboarding or public sandboxes stay cleanly isolated from private classroom sessions (`is_demo=0`).

---

## Visual Tour (Captured Live `1440x900` UI)

> All screenshots below were captured directly from the running OBSERVOX v2.0.0 Streamlit application populated with synthetic classroom fixtures (`scripts/generate_demo.py`).

### Primary Workspaces

| Overview Dashboard | Session Studio | Attendance Manager |
|---|---|---|
| [![Overview Dashboard](assets/screenshots/01-dashboard-overview.png)](assets/screenshots/01-dashboard-overview.png) | [![Session Studio](assets/screenshots/02-live-session-studio.png)](assets/screenshots/02-live-session-studio.png) | [![Attendance Manager](assets/screenshots/03-attendance-manager.png)](assets/screenshots/03-attendance-manager.png) |

| Multimodal Analytics (Light) | Multimodal Analytics (Dark Theme) | AI Teaching Assistant |
|---|---|---|
| [![Multimodal Analytics](assets/screenshots/04-multimodal-analytics.png)](assets/screenshots/04-multimodal-analytics.png) | [![Dark Theme](assets/demo/analytics-dark-theme.png)](assets/demo/analytics-dark-theme.png) | [![AI Teaching Assistant](assets/screenshots/05-ai-teaching-assistant.png)](assets/screenshots/05-ai-teaching-assistant.png) |

| Session History | Reports & Exports | Research & MLOps |
|---|---|---|
| [![Session History](assets/screenshots/06-session-history.png)](assets/screenshots/06-session-history.png) | [![Reports and Exports](assets/screenshots/07-session-reports.png)](assets/screenshots/07-session-reports.png) | [![Research and MLOps](assets/screenshots/08-research-mlops.png)](assets/screenshots/08-research-mlops.png) |

| Settings | Privacy Center | System Diagnostics |
|---|---|---|
| [![Settings](assets/screenshots/09-settings-configuration.png)](assets/screenshots/09-settings-configuration.png) | [![Privacy Center](assets/screenshots/10-privacy-center.png)](assets/screenshots/10-privacy-center.png) | [![System Diagnostics](assets/screenshots/11-system-diagnostics.png)](assets/screenshots/11-system-diagnostics.png) |

---

## System Architecture

```mermaid
flowchart TB
    subgraph Presentation["Presentation & HTTP API"]
        UI["Streamlit Dashboard (app.py - 11 Workspaces)"]
        API["FastAPI Service (src/observox/api)"]
    end

    subgraph Edge["Privacy & Input Validation"]
        PRIV["Consent & Biometric Isolation (observox.privacy)"]
        SEC["Magic Bytes, Byte Quotas, Path Guard (observox.utils.security)"]
        AUTH["PBKDF2-HMAC-SHA256 + Signed Bearer + RBAC"]
    end

    subgraph Core["Local-First Multimodal Engine"]
        VIS["Vision: MediaPipe BlazeFace + Anonymous ByteTrack"]
        AUD["Audio: RMS, ZCR, Spectral VAD + SNR/Clipping Diagnostics"]
        FUS["Synchronizer & Confidence-Aware Fusion (5s Windows)"]
        REC["Deterministic Pedagogical Rule Engine + Evidence Trace"]
    end

    subgraph Data["Services & Storage"]
        SVC["SessionService / ProcessingService / ExportService"]
        DB[("SQLite WAL / PostgreSQL Engine (v001-v003 Migrations)")]
    end

    UI --> SEC --> SVC
    API --> AUTH --> SVC
    SVC --> PRIV
    SVC --> VIS --> FUS --> REC --> DB
    SVC --> AUD --> FUS
    SVC --> DB
```

See all 10 architecture, component, data-flow, ER, sequence, deployment, and CI/CD Mermaid specs in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and [`docs/architecture/`](docs/architecture/).

---

## Key Capabilities

- **11-Workspace Streamlit Platform:** URL-routable navigation (`?page=overview`, `?theme=dark|light`), persistent settings stored in `app_settings`, Light (*Clinical Slate*) & Dark (*Night Studio*) themes, interactive Plotly charts, CSV/JSON/HTML exports.
- **Vision & Tracking (`src/observox/vision/`):** Offline-default (`allow_network_download=False`) MediaPipe face detector with adaptive CLAHE low-light normalization, blur estimation, two-stage ByteTrack IoU tracker, and disappearance-tolerant presence calculations.
- **Acoustic Signal Engine (`src/observox/audio/`):** 16 kHz mono windowed RMS energy, zero-crossing rate, spectral centroid voice activity detection, SNR dB & clipping checks, and discussion turn-taking detection.
- **FastAPI Backend (`src/observox/api/`):** Decoupled REST endpoints for health checks, sessions, attendance, analytics, reports, recommendations, authentication, and audit queries.
- **Reproducible Database (`src/observox/database/`):** Forward-only schema migrations (`v001`–`v003`) supporting 14 normalized tables, parameterized queries, WAL concurrency, audit logs, and one-click retention/demo purges.
- **Isolated MLOps Research Module (`src/observox/intelligence/`, `src/observox/mlops/`):** Synthetic dataset generators, session-level `GroupKFold` leakage-free splits, Logistic Regression / Random Forest / Gradient Boosting classifiers, anomaly detectors, file-backed `ExperimentTracker`, and SHA-256 `ModelRegistry`.

---

## Quick Start (Local Installation — Mode A)

### Prerequisites
- **Python:** 3.11+ (`requirements.txt` verified on Python 3.11.15)
- **Optional System Tools:** `ffmpeg` (only needed to extract audio streams inside uploaded `.mp4`/`.avi`/`.mov` files; synthetic simulations, `.wav` uploads, and frame tracking run without `ffmpeg`).

### Step-by-Step Setup

```bash
# 1. Clone the repository
git clone https://github.com/TiPoPoNi/multimodal-attendance-agent.git
cd multimodal-attendance-agent

# 2. Create and activate virtual environment
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate

# 3. Install dependencies & configure environment
pip install -r requirements.txt
cp .env.example .env

# 4. Download & SHA-256 verify local MediaPipe model weights (~230 KB)
python scripts/setup_models.py

# 5. Verify installation, database migrations, and model integrity
python scripts/verify_installation.py

# 6. Populate 3 synthetic demonstration sessions into local SQLite
python scripts/generate_demo.py --count 3

# 7. Launch the Streamlit UI
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

---

## Optional Services (FastAPI Backend & Docker)

### Run FastAPI REST API

```bash
uvicorn observox.api.app:app --app-dir src --host 127.0.0.1 --port 8000
```

Interactive OpenAPI docs are served at `http://127.0.0.1:8000/docs`.

### Run via Docker Compose

> Note: Docker Engine was not executed locally on the Windows host during build generation; container definitions are validated via `.github/workflows/docker.yml`.

```bash
cp .env.example .env
docker compose up --build
```

---

## Deployment Modes (Privacy Separation)

| Feature | Mode A: Private Local / Classroom Deployment | Mode B: Public Portfolio / Demo Sandbox |
|---|---|---|
| **Environment Flag** | `OBSERVOX_DEMO_MODE=false` | `OBSERVOX_DEMO_MODE=true` |
| **Live Camera & Microphone** | Enabled (consent-gated locally) | Strictly disabled in software |
| **Uploaded MP4 / WAV Processing** | Enabled (`DELETE_RAW_MEDIA_AFTER_PROCESSING=true`) | Disabled (`assert_demo_mode_hardware_isolation`) |
| **Synthetic Classroom Simulation** | Available (tagged `is_demo=1`) | Primary interactive exploration mode |
| **Database Isolation** | Separates `is_demo=0` private vs `is_demo=1` demo records | Ephemeral sandbox database |

A lightweight static GitHub Pages overview portal is available in [`docs_site/index.html`](docs_site/index.html).

---

## Configuration (`.env.example`)

All configuration values are injected via environment variables or updated persistently via the **Settings** workspace (SQLite `app_settings`). Key variables:

- `APP_ENV` / `OBSERVOX_ENV`: `development` or `production`
- `OBSERVOX_DEMO_MODE`: `true` disables physical hardware ingestion for hosted demos
- `DATABASE_PATH` / `OBSERVOX_DATABASE_PATH`: SQLite path (`data/sessions/attendance.db`)
- `OBSERVOX_ALLOW_MODEL_DOWNLOAD`: `false` enforces strict offline operation
- `DELETE_RAW_MEDIA_AFTER_PROCESSING`: `true` immediately unlinks uploaded temporary media files
- `AUTH_SECRET_KEY`: Signing key override for FastAPI bearer tokens (never use default in networked deployments)

---

## Verified Test Coverage & Empirical Benchmarks

### Automated Verification (`docs/TEST_REPORT.md`)

- **Pytest Suite:** `213 passed`, `0` failed, `0` skipped (`78.26s`, Python 3.11.15) across unit, integration, API, database migration (`v001`–`v003`), privacy control, CLI script smoke, and full 11-workspace Streamlit `AppTest` checks.
- **Measured Line Coverage:** **`84.52%`** overall (`6,680 / 7,903` statements across `src/observox/` & `src/attendance_agent/`), including `100.0%` on `privacy`, `95.6%` on `core`, `93.3%` on `api`, and `89.8%` on `intelligence`.
- **Code Quality & Security Audits:** `ruff check src/ tests/ scripts/` passed (`0` errors); `pip-audit -r requirements.txt` reported `No known vulnerabilities found`.

### Reproducible Subsystem Benchmarks (`docs/benchmarks/BENCHMARK_RESULTS.md`)

Measured on Windows 10/11 (`Intel64`, 12 logical cores, Python 3.11.15, synthetic deterministic fixtures):

| Subsystem | Observed Measurement | Source |
|---|---|---|
| **MediaPipe BlazeFace Detection** | `11.42 ms` (`87.5 FPS`) standard; `16.45 ms` (`60.8 FPS`) with CLAHE enhancement | `benchmark_master_results.json` |
| **Spectral VAD (5 Noise Regimes)** | `0.9612` (`Interactive`) to `0.9794` (`5 dB HVAC noise`) F1 at `~25x` real-time speed | `benchmark_master_results.json` |
| **Confidence-Aware Fusion** | `4,758 - 6,627` 5s windows/sec; gracefully degrades confidence under blur/clipping | `benchmark_master_results.json` |
| **ML Activity Classification (200 Test Win)** | `LogisticRegression`: `96.5%` Acc (`0.87 ms/win`); `RandomForest`: `96.5%` Acc (`39.21 ms/win`) | `benchmark_master_results.json` |
| **ML Anomaly Detection Tradeoff** | Univariate `3-Sigma` (`F1 0.8219`, `0.60 us`) outperformed `IsolationForest` (`F1 0.7595`, `222.57 us`) on threshold fixtures | `benchmark_master_results.json` |
| **60-Minute End-to-End Scaling** | `720` windows (`36,000` frames) processed in `92.17s` (`39.1x` real-time), `45.28 MB` Peak RAM | `benchmark_performance_report.json` |

Run locally:

```bash
python scripts/train.py --model-type random_forest --num-sessions 25 --windows-per-session 40
python scripts/run_all_benchmarks.py --output-json benchmark_master_results.json
python scripts/benchmark_performance.py --output benchmark_performance_report.json
```

---

## Security & Privacy Documentation

- **Security Policy:** [`SECURITY.md`](SECURITY.md) & [`docs/SECURITY.md`](docs/SECURITY.md)
- **Threat Model (STRIDE / OWASP):** [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md)
- **Privacy Architecture & Minor-Safety Safeguards:** [`docs/PRIVACY.md`](docs/PRIVACY.md)

> **Compliance Disclaimer:** Software controls do not substitute for institutional legal review. Deployers operating with minor/K-12 learners or regulated educational records must complete their own institutional consent, signage, DPIA, and local privacy reviews before enabling live capture.

---

## Project Structure

```text
multimodal-attendance-agent/
├── app.py                          # Streamlit 11-workspace presentation router
├── pyproject.toml                  # Package metadata, pytest, ruff & coverage config
├── requirements.txt                # Pinned runtime dependencies
├── Dockerfile / docker-compose.yml # Hardened non-root container deployment
├── .streamlit/config.toml          # Explicit Clinical Slate Light theme & XSRF protection
├── assets/
│   ├── screenshots/                # 11 verified 1440x900 live UI captures
│   └── demo/                       # Dark theme & mobile responsive captures
├── docs/
│   ├── architecture/               # 10 Mermaid architecture, ER, sequence & CI/CD .mmd specs
│   ├── benchmarks/                 # Reproducible hardware/benchmark logs (BENCHMARK_RESULTS.md)
│   ├── PRIVACY.md                  # Privacy safeguards & minor-safety limitations
│   ├── THREAT_MODEL.md             # STRIDE & ML artifact threat model
│   └── TEST_REPORT.md              # Automated verification & coverage summary
├── docs_site/index.html            # Static GitHub Pages Mode B portfolio showcase
├── scripts/                        # setup_models.py, generate_demo.py, verify_installation.py, benchmarks
├── src/
│   ├── observox/                   # Core modules: api, vision, audio, fusion, agent, analytics, database, privacy, ui
│   └── attendance_agent/           # Backward-compatible v1.0.0 shims
└── tests/                          # Unit, API, DB migration, security, UI AppTest & smoke suites
```

---

## Contributing & License

- **License:** Distributed under the [MIT License](LICENSE).
- **Bug Reports & Feature Requests:** Please open an issue using [`.github/ISSUE_TEMPLATE/`](.github/ISSUE_TEMPLATE/) and follow [`.github/pull_request_template.md`](.github/pull_request_template.md) for pull requests.
- **Release History:** See [`CHANGELOG.md`](CHANGELOG.md).
