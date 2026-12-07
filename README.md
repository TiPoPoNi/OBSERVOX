# Multimodal Attendance & Engagement Agent (`OBSERVOX v2.0.0`)

<p align="center">
  <strong>An explainable, local-first multimodal classroom intelligence and teacher-assisted attendance platform.</strong>
</p>

<p align="center">
  <a href="https://tipoponi.github.io/multimodal-attendance-agent/"><strong>Live Interactive GitHub Pages Web App</strong></a> ·
  <a href="docs/ARCHITECTURE.md">Architecture Diagrams</a> ·
  <a href="docs/benchmarks/BENCHMARK_RESULTS.md">Empirical Benchmarks</a> ·
  <a href="docs/PRIVACY.md">Privacy &amp; Ethics</a>
</p>

<p align="center">
  <a href="https://github.com/TiPoPoNi/multimodal-attendance-agent/actions/workflows/ci.yml"><img src="https://github.com/TiPoPoNi/multimodal-attendance-agent/actions/workflows/ci.yml/badge.svg" alt="CI Quality Gate"></a>
  <a href="https://github.com/TiPoPoNi/multimodal-attendance-agent/actions/workflows/deploy-pages.yml"><img src="https://github.com/TiPoPoNi/multimodal-attendance-agent/actions/workflows/deploy-pages.yml/badge.svg" alt="Deploy GitHub Pages"></a>
  <a href="https://github.com/TiPoPoNi/multimodal-attendance-agent/actions/workflows/security.yml"><img src="https://github.com/TiPoPoNi/multimodal-attendance-agent/actions/workflows/security.yml/badge.svg" alt="Security Audit"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-blue.svg" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/license-MIT-green.svg" alt="MIT License">
  <img src="https://img.shields.io/badge/privacy-Zero%20Biometrics-059669.svg" alt="Zero Biometrics">
</p>

---

## Executive Overview

**Live Public Demo (GitHub Pages):** https://tipoponi.github.io/multimodal-attendance-agent/ *(intended GitHub Pages production endpoint deployed from [`docs_site/`](docs_site/) via `.github/workflows/deploy-pages.yml`)*

**OBSERVOX (`Multimodal Attendance & Engagement Agent`)** combines anonymous visual presence estimation, acoustic voice-activity analysis, confidence-aware multimodal fusion, and deterministic pedagogical pacing rules into two clearly separated surfaces:

1. **Public GitHub Pages Web Application (`docs_site/`):** A standalone, browser-native HTML/CSS/JS interactive dashboard opening directly into synthetic session simulation, multimodal signal timelines, demo attendance confirmation & audit logs, verified offline benchmark tables, and historical local UI captures—with **zero external servers** and **zero real student data**. *(Note: Python computer vision, audio processing, ML training, and SQLite/FastAPI do not run on static GitHub Pages.)*
2. **Local Python Engine & FastAPI Backend (`src/observox/`):** Full local edge processing with OpenCV/MediaPipe face detection, `librosa`/SciPy spectral VAD, confidence-aware fusion, SQLite WAL (`v001`–`v003` migrations) / PostgreSQL abstraction, and REST API endpoints (`uvicorn observox.api.app:app`).

> **Epistemic & Ethical Scope Notice:** OBSERVOX measures **observable physical classroom signals only** (anonymous face presence intervals, spatial motion levels, acoustic RMS energy, and turn-taking dynamics). It never generates facial embeddings or voiceprints, never identifies individuals across sessions, never grades or disciplines students, and never claims to measure internal psychological engagement, emotion, or comprehension. Instructors retain full authority over final attendance confirmations.

---

## Public Web Application Screenshots (`docs_site/`)

| Dashboard & Synthetic Simulator (Light) | Dashboard (Night Studio Dark) | Multimodal Signal Analytics |
|---|---|---|
| [![GitHub Pages Overview](assets/screenshots/web/01-pages-overview.png)](assets/screenshots/web/01-pages-overview.png) | [![GitHub Pages Dark Mode](assets/screenshots/web/06-pages-dark-mode.png)](assets/screenshots/web/06-pages-dark-mode.png) | [![GitHub Pages Analytics](assets/screenshots/web/02-pages-analytics.png)](assets/screenshots/web/02-pages-analytics.png) |

| Attendance Manager (Demo Roster) | Verified Benchmarks Explorer | Mobile Responsive (`390x844`) |
|---|---|---|
| [![GitHub Pages Attendance](assets/screenshots/web/03-pages-attendance.png)](assets/screenshots/web/03-pages-attendance.png) | [![GitHub Pages Benchmarks](assets/screenshots/web/04-pages-benchmarks.png)](assets/screenshots/web/04-pages-benchmarks.png) | [![GitHub Pages Mobile](assets/screenshots/web/07-pages-mobile.png)](assets/screenshots/web/07-pages-mobile.png) |

<details>
<summary><strong>Historical Local Dashboard v2.0.0 Screenshots (Pre-Streamlit Removal Archive)</strong></summary>

These `1440x900` captures document the historical local Streamlit v2.0.0 interface preserved under [`assets/screenshots/historical/`](assets/screenshots/historical/) for architectural reference after transitioning public web presentation cleanly to GitHub Pages (`docs_site/`):

- [`01-dashboard-overview.png`](assets/screenshots/historical/01-dashboard-overview.png) · [`02-live-session-studio.png`](assets/screenshots/historical/02-live-session-studio.png) · [`03-attendance-manager.png`](assets/screenshots/historical/03-attendance-manager.png) · [`04-multimodal-analytics.png`](assets/screenshots/historical/04-multimodal-analytics.png)
- [`05-ai-teaching-assistant.png`](assets/screenshots/historical/05-ai-teaching-assistant.png) · [`06-session-history.png`](assets/screenshots/historical/06-session-history.png) · [`07-session-reports.png`](assets/screenshots/historical/07-session-reports.png) · [`08-research-mlops.png`](assets/screenshots/historical/08-research-mlops.png)
- [`09-settings-configuration.png`](assets/screenshots/historical/09-settings-configuration.png) · [`10-privacy-center.png`](assets/screenshots/historical/10-privacy-center.png) · [`11-system-diagnostics.png`](assets/screenshots/historical/11-system-diagnostics.png)

</details>

---

## Architecture & Capabilities Comparison

| Capability | GitHub Pages Web App (`docs_site/`) | Local Python Engine & FastAPI (`src/observox/`) |
|---|---|---|
| **Runtime Environment** | Browser HTML/CSS/JS (static, serverless) | Local Python 3.11+ workstation or Docker container |
| **Multimodal Fusion & Rules** | In-browser confidence-aware JS simulator | Full synchronized 5s Python engine (`Early` / `Late` / `Confidence-Aware`) |
| **Camera Face Detection & ByteTrack** | Synthetic spatial tracks only | Local OpenCV + offline MediaPipe BlazeFace (`allow_network_download=False`) |
| **Audio VAD & Quality Diagnostics** | Synthetic acoustic profiles | Local `sounddevice` / `librosa` / SciPy spectral VAD & SNR estimation |
| **Persistence & Attendance Audit** | Ephemeral browser `localStorage` | SQLite WAL (`v001`–`v003` migrations) / PostgreSQL abstraction |
| **Security & REST Endpoints** | Client-side static UI only | FastAPI (`/api/v1/*`) + PBKDF2-HMAC-SHA256 + Signed Bearer + RBAC |

### System Pipeline

```mermaid
flowchart TB
    subgraph PublicWeb["Public Browser Demo (GitHub Pages: docs_site/)"]
        GHP["Static HTML/CSS/JS Dashboard"] --> JS_SIM["Client-Side Synthetic Simulator & Charts (localStorage)"]
    end

    subgraph LocalEngine["Local Python Engine & FastAPI Backend (src/observox/)"]
        API["FastAPI Service (:8000)"] --> SVC["SessionService / ProcessingService / ExportService"]
        SVC --> VIS["Vision: Offline MediaPipe BlazeFace + Anonymous ByteTrack"]
        SVC --> AUD["Audio: RMS, ZCR, Spectral VAD + SNR/Clipping Diagnostics"]
        VIS --> FUS["Synchronizer & Confidence-Aware Fusion (5s Windows)"]
        AUD --> FUS
        FUS --> REC["Deterministic Pedagogical Rules + Evidence Trace"]
        FUS --> DB[("SQLite WAL / PostgreSQL Engine (v001-v003 Migrations)")]
        REC --> DB
    end
```

See all 10 Mermaid architecture, component, data-flow, ER, sequence, deployment, and CI/CD diagrams in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and [`docs/architecture/`](docs/architecture/).

---

## Local Python Engine Installation & Execution

### Prerequisites
- **Python:** 3.11+ (`requirements.txt` verified on Python 3.11.15)
- **Optional System Tools:** `ffmpeg` (only required to extract audio tracks from uploaded `.mp4`/`.avi`/`.mov` files; synthetic generation, `.wav` loading, and visual tracking run without `ffmpeg`).

```bash
# 1. Clone the repository
git clone https://github.com/TiPoPoNi/multimodal-attendance-agent.git
cd multimodal-attendance-agent

# 2. Create and activate a virtual environment
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate

# 3. Install Python dependencies & copy configuration template
pip install -r requirements.txt
cp .env.example .env

# 4. Download & SHA-256 verify local MediaPipe weights (~230 KB)
python scripts/setup_models.py

# 5. Verify environment, dependencies, SQLite WAL migrations & model checksum
python scripts/verify_installation.py

# 6. Seed 3 synthetic demo sessions into local SQLite storage
python scripts/generate_demo.py --count 3

# 7. Launch the FastAPI backend API locally
uvicorn observox.api.app:app --app-dir src --host 127.0.0.1 --port 8000
```

Interactive OpenAPI documentation is available at `http://127.0.0.1:8000/docs`.

### Run via Docker Compose (Local API Service)

```bash
cp .env.example .env
docker compose up --build
```

*(Note: Container execution was configured in `Dockerfile` and `.github/workflows/docker.yml`, and was not executed locally on the Windows host where no Docker daemon is installed.)*

---

## GitHub Pages Deployment (`docs_site/`)

Automated deployment is configured cleanly via [`.github/workflows/deploy-pages.yml`](.github/workflows/deploy-pages.yml):
1. Runs `pytest tests/test_docs_site.py -v` to confirm zero broken asset links or configuration drift.
2. Configures GitHub Pages (`actions/configure-pages@v5`) and packages `./docs_site` (`actions/upload-pages-artifact@v3`).
3. Deploys exclusively to GitHub Pages (`actions/deploy-pages@v4`) targeting `https://tipoponi.github.io/multimodal-attendance-agent/` on pushes to `main` or manual `workflow_dispatch`.

Preview `docs_site/` locally:

```bash
python -m http.server 8522 --directory docs_site
```

---

## Empirical Python Engine Benchmarks (`docs/benchmarks/BENCHMARK_RESULTS.md`)

Measured on Windows (`Intel64`, 12 logical cores, Python 3.11.15, synthetic deterministic fixtures):

| Subsystem | Observed Measurement | Source |
|---|---|---|
| **MediaPipe BlazeFace Detection** | `11.42 ms` (`87.5 FPS`) standard; `16.45 ms` (`60.8 FPS`) with CLAHE enhancement | `benchmark_master_results.json` |
| **Spectral VAD (5 Noise Regimes)** | `0.9612` (`Interactive`) to `0.9794` (`5 dB HVAC noise`) F1 at `~25x` real-time speed | `benchmark_master_results.json` |
| **Confidence-Aware Fusion** | `4,758 - 6,627` 5s windows/sec; gracefully degrades confidence under blur/clipping | `benchmark_master_results.json` |
| **ML Activity Classification (200 Test Win)** | `LogisticRegression`: `96.5%` Acc (`0.87 ms/win`); `RandomForest`: `96.5%` Acc (`39.21 ms/win`) | `benchmark_master_results.json` |
| **ML Anomaly Detection Tradeoff** | Univariate `3-Sigma` (`F1 0.8219`, `0.60 us`) outperformed `IsolationForest` (`F1 0.7595`, `222.57 us`) | `benchmark_master_results.json` |
| **60-Minute End-to-End Scaling** | `720` windows (`36,000` frames) processed in `92.17s` (`39.1x` real-time), `45.28 MB` Peak RAM | `benchmark_performance_report.json` |

---

## Security & Privacy Documentation

- **Security Policy:** [`SECURITY.md`](SECURITY.md) & [`docs/SECURITY.md`](docs/SECURITY.md)
- **Threat Model (STRIDE / OWASP):** [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md)
- **Privacy Safeguards & Minor-Safety Limitations:** [`docs/PRIVACY.md`](docs/PRIVACY.md)

> **Compliance Disclaimer:** Software controls do not substitute for institutional legal review. Deployers operating with minor/K-12 learners or regulated educational records must complete their own institutional consent, signage, DPIA, and local privacy reviews before enabling live local capture.

---

## Project Structure

```text
multimodal-attendance-agent/
├── docs_site/                      # Standalone GitHub Pages web app (index.html, styles.css, app.js, assets, data)
├── src/
│   ├── observox/                   # Python engine: api, auth, vision, audio, fusion, agent, analytics, database, privacy, services
│   └── attendance_agent/           # Backward-compatible v1.0.0 shims
├── scripts/                        # setup_models.py, generate_demo.py, verify_installation.py, training & benchmarks
├── tests/                          # Unit, API, DB migration, security, privacy, CLI smoke & docs_site test suites
├── docs/
│   ├── architecture/               # 10 Mermaid architecture, ER, sequence & CI/CD specs (.mmd)
│   ├── benchmarks/                 # Reproducible empirical benchmark logs (BENCHMARK_RESULTS.md)
│   └── ...                         # PRIVACY.md, THREAT_MODEL.md, SECURITY.md, TEST_REPORT.md, INTERVIEW_GUIDE.md
├── assets/screenshots/
│   ├── web/                        # Live GitHub Pages web app screenshots (1440x900 & 390x844 mobile)
│   └── historical/                 # Archived Streamlit v2.0.0 local UI screenshots
├── Dockerfile / docker-compose.yml # Hardened non-root FastAPI container configuration
├── .github/workflows/              # ci.yml, deploy-pages.yml, docker.yml, security.yml
├── pyproject.toml                  # Package metadata, pytest, ruff & coverage config
└── requirements.txt                # Runtime Python dependencies (zero Streamlit dependencies)
```

---

## License & Contributing

Distributed under the [MIT License](LICENSE). See [`.github/ISSUE_TEMPLATE/`](.github/ISSUE_TEMPLATE/), [`.github/pull_request_template.md`](.github/pull_request_template.md), and [`CHANGELOG.md`](CHANGELOG.md).
