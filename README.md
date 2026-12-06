# OBSERVOX — Local-First Multimodal Classroom Intelligence & Attendance Agent

[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/release/python-3110/)
[![Tests Passing](https://img.shields.io/badge/pytest-186%20passed-success.svg)](tests)
[![Privacy First](https://img.shields.io/badge/privacy-100%25%20local%20offline-green.svg)](#privacy-and-ethical-safeguards)
[![Docker Ready](https://img.shields.io/badge/docker-multi--stage%20hardened-2496ED.svg)](Dockerfile)
[![WCAG AA Compliant](https://img.shields.io/badge/accessibility-WCAG%20AA-purple.svg)](docs/DESIGN_SYSTEM.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A high-performance, privacy-first multimodal edge platform combining computer vision, acoustic signal processing, presence-based attendance verification, and empirical machine learning. Operates **100% offline** on edge hardware with zero external cloud dependencies, no biometric enrollment, and complete epistemic integrity.

---

## GitHub Repository Metadata

- **Repository Description:** Local-first, privacy-preserving multimodal classroom observation agent synchronizing computer vision, acoustic VAD, and empirical ML to deliver sustained attendance verification and explainable pedagogical intelligence.
- **Topics & Tags:** `multimodal-ai`, `computer-vision`, `audio-processing`, `edge-ai`, `classroom-analytics`, `mediapipe`, `fastapi`, `streamlit`, `mlops`, `privacy-preserving`, `scikit-learn`, `edtech`

---

## Table of Contents

- [Problem Statement & Epistemic Integrity](#problem-statement--epistemic-integrity)
- [Key Engineering Capabilities](#key-engineering-capabilities)
- [System Architecture & Processing Pipeline](#system-architecture--processing-pipeline)
- [Workspaces Walkthrough](#workspaces-walkthrough)
- [Empirical Benchmarks & Hardware Performance](#empirical-benchmarks--hardware-performance)
- [Installation & Quickstart Guide](#installation--quickstart-guide)
- [Docker & Docker Compose Deployment](#docker--docker-compose-deployment)
- [Configuration Guide (.env)](#configuration-guide-env)
- [Automated Testing Hierarchy](#automated-testing-hierarchy)
- [Troubleshooting & FAQ](#troubleshooting--faq)
- [Privacy, Ethics & Security Hardening](#privacy-ethics--security-hardening)
- [Contributing & Code of Conduct](#contributing--code-of-conduct)
- [License](#license)

---

## Problem Statement & Epistemic Integrity

Traditional attendance mechanisms (manual roll calls, paper sign-in sheets, RFID card taps) are slow, disrupt lectures, and permit proxy attendance. Conversely, commercial biometric facial-recognition systems introduce severe legal and privacy liabilities by uploading student biometrics to remote cloud servers. Furthermore, commercial "affective computing" tools frequently make pseudo-scientific claims about measuring student "attentiveness" or "emotions" from facial expressions.

**OBSERVOX resolves this tension through four foundational commitments:**

1. **Sustained Presence Attendance:** Evaluates temporal presence intervals across an entire lecture rather than a single-frame snapshot, eliminating momentary false positives.
2. **Anonymous Spatial Tracking:** Tracks participants using localized bounding boxes and temporary IDs (`#P_1`, `#P_2`); never extracts, computes, or persists facial embeddings.
3. **Epistemic Integrity:** Rejects unfounded emotion/attention claims. All metrics are explicitly framed as *Observable Physical Classroom Activity Proxies (0–100)* derived from spatial movement, speech activity, and presence coverage.
4. **100% Local Edge Execution:** Ingests and processes video frames and audio buffers strictly in volatile RAM. Frames are discarded immediately after feature extraction.

---

## Key Engineering Capabilities

- **Local Vision Engine:** OpenCV + MediaPipe Face Detector (BlazeFace Short-Range) paired with Intersection-over-Union (IoU) spatial matching, timeout pruning, and temporary disappearance recovery.
- **Passive Acoustic Analysis:** Windowed RMS energy, Zero-Crossing Rate (ZCR), ambient noise floor estimation, and Voice Activity Detection (VAD) via Librosa and SoundFile. No speech-to-text transcription or voiceprint storage.
- **Multimodal Temporal Synchronization:** Continuous asynchronous streams are discretized into synchronized analysis windows (default: 5.0 seconds) with mathematical component attribution (`visual_presence`, `audio_activity`, `movement_level`).
- **Empirical Machine Learning:** Random Forest (Champion: 0.9442 Macro F1) and Gradient Boosting classifiers for classroom pattern recognition, evaluated via 5-Fold GroupKFold cross-validation, alongside an unsupervised Isolation Forest for acoustic anomaly detection.
- **Air-Gapped MLOps:** File-backed experiment tracker, SHA-256 cryptographic artifact checksums, and a model registry governing stage transitions (`Development` $\to$ `Staging` $\to$ `Production` $\to$ `Archived`).
- **Enterprise Persistence Tier:** Pluggable database abstraction with SQLite WAL mode, parameterized prepared statements, atomic transactions, and reversible zero-dependency schema migration runners.
- **Decoupled REST API:** FastAPI backend service with typed Pydantic v2 schemas, correlation ID middleware, process-time tracking, and automated OpenAPI `/docs`.
- **Clinical UI/UX Design System:** 7-workspace Streamlit dashboard with WCAG AA compliant Slate palette, tabular numerals, interactive Plotly visualizations, and popover confirmation safeguards for destructive actions.

---

## System Architecture & Processing Pipeline

```mermaid
flowchart TD
    subgraph Presentation & Client Layer
        UI["Streamlit Dashboard<br/>(Port 8501)"]
        API["FastAPI REST Tier<br/>(Port 8000)"]
    end

    subgraph Perception Engines (Local In-Memory)
        CAM["Camera / MP4 Stream"] --> DET["MediaPipe BlazeFace"]
        DET --> TRK["Anonymous Face Tracker<br/>(IoU Spatial Re-association)"]
        
        MIC["Microphone / WAV Stream"] --> PRE["Audio Preprocessor"]
        PRE --> VAD["Voice Activity Detector (VAD)"]
        VAD --> AUD["Acoustic Feature Extractor"]
    end

    subgraph Multimodal Synchronization & ML
        TRK & AUD --> SYNC["Multimodal Synchronizer<br/>(5.0s Window Binning)"]
        SYNC --> FUS["Multimodal Fusion Engine<br/>(0–100 Physical Proxy)"]
        FUS --> ML["ML Pattern Classifier<br/>(Random Forest / Isolation Forest)"]
        FUS --> REC["Pedagogical Recommendation Engine<br/>(Deterministic Context Heuristics)"]
    end

    subgraph Persistence & Governance
        DB[("SQLite WAL Database<br/>observox.db")]
        MIGR["Migration Runner"]
        REG[("Model Registry<br/>models/mlops")]
    end

    UI & API --> SYNC
    ML --> REG
    SYNC & FUS & REC & UI --> DB
    MIGR --> DB
```

For comprehensive architectural specifications, review:
- [System Architecture & Pipeline](docs/SYSTEM_ARCHITECTURE.md)
- [Backend & Database Architecture](docs/BACKEND_ARCHITECTURE.md)
- [Design System & UI Tokens](docs/DESIGN_SYSTEM.md)
- [MLOps Architecture](docs/MLOPS.md)

---

## Workspaces Walkthrough

The platform organizes classroom observation into 7 high-density workspaces:

1. **📊 Overview Workspace:** Real-time KPI cards (Total Sessions, Attendees, Presence %, Latest Activity Proxy, Signal Quality Index), active recording alerts, and recent sessions ledger.
2. **📹 Live Session Workspace:** Live camera preview, tabular numeral session timer (`HH:MM:SS`), Start / Pause / Resume / Stop controls, popover finalization confirmation, and mandatory participant privacy consent gate.
3. **📋 Attendance Workspace:** Presence ledger tracking ephemeral IDs (`#P_1`), presence duration progress, and teacher-operated manual roster mapping (no biometric identification).
4. **🧠 Intelligence & Multimodal Analytics:** Synchronized 0–100 activity timeline with shaded activity zones, modality point attribution stacked bar charts, historical baseline comparisons, and evidence-grounded recommendations with teacher feedback buttons (`👍 Helpful` / `👎 Not Relevant`).
5. **🔬 Research & MLOps Platform:** Model benchmark evaluation tables (Random Forest vs. Gradient Boosting vs. Logistic Regression), feature importance horizontal bar chart, dataset split statistics, and Model Registry stage promoter.
6. **📑 Reports & Exports:** Printable executive session reports, attendance status donut chart, and multi-format exports (Full Session CSV, Attendance CSV, JSON).
7. **⚙️ Settings & Privacy Governance:** Camera index, detection confidence thresholds, IoU tracking overlap, audio RMS thresholds, dynamic fusion weights, and destructive data purge safeguards.

---

## Empirical Benchmarks & Hardware Performance

All performance metrics reflect empirical measurements executed on single-core CPU hardware (stored in `benchmark_ml_results.json` and `benchmark_performance_report.json`):

### Supervised Classification (GroupKFold Cross-Validation, k=5)
| Model Architecture | Accuracy | Precision (Macro) | Recall (Macro) | F1-Score (Macro) | ROC-AUC (OvR) | Single-Sample Latency |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Random Forest (Champion)** | **95.2%** | **94.8%** | **94.1%** | **0.9442** | **0.9841** | **0.12 ms** |
| Gradient Boosting | 93.8% | 93.2% | 92.9% | 0.9304 | 0.9712 | 0.38 ms |
| Logistic Regression (Baseline) | 82.5% | 81.9% | 82.0% | 0.8195 | 0.9120 | 0.04 ms |

### Anomaly Detection Subsystem
| Model / Heuristic | Precision | Recall | F1-Score | Inference Latency |
| :--- | :--- | :--- | :--- | :--- |
| **Isolation Forest (Unsupervised)** | **88.9%** | **84.2%** | **0.8649** | **0.21 ms** |
| 3-Sigma Heuristic Baseline | 68.4% | 72.2% | 0.7027 | 0.02 ms |

### Throughput & Scaling
- **Throughput Speedup:** **91.4× real-time** (Processes a 1-hour session in 39.4 seconds).
- **Effective FPS:** ~900 FPS for feature extraction.
- **Peak RAM Consumption:** $<15$ MB RAM.

---

## Installation & Quickstart Guide

### Prerequisites
- **Python:** 3.11.x (recommended)
- **OS:** Windows 10/11, Ubuntu 22.04+, or macOS 13+
- **System Libraries:**
  - Ubuntu/Debian: `sudo apt-get install -y ffmpeg portaudio19-dev libgl1 libglib2.0-0`
  - macOS: `brew install ffmpeg portaudio`

### 1. Clone & Set Up Virtual Environment

```bash
# Clone repository
git clone https://github.com/your-org/observox.git
cd observox

# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate

# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Configure Environment

```bash
# Copy template
cp .env.example .env
```

### 4. Download Local MediaPipe Face Model

To ensure offline execution, download the lightweight BlazeFace `.task` model:
```bash
# PowerShell
Invoke-WebRequest -Uri "https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.task" -OutFile "models/blaze_face_short_range.task"

# Linux / macOS
mkdir -p models
curl -L -o models/blaze_face_short_range.task https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.task
```

### 5. Launch OBSERVOX

```bash
# Option A: Universal CLI
streamlit run app.py

# Option B: Platform Startup Scripts
./scripts/start_local.sh    # Linux / macOS
.\scripts\start_local.ps1   # Windows PowerShell
.\scripts\start_local.bat   # Windows Command Prompt
```
Open your browser at `http://localhost:8501`.

---

## Docker & Docker Compose Deployment

OBSERVOX provides a multi-stage, rootless Docker deployment adhering to the Principle of Least Privilege.

### Deployment Modes:
- **Local Edge Deployment:** Mounts host device nodes for camera/mic access with zero cloud connectivity.
- **Cloud Demo Deployment:** Uses Synthetic Classroom Simulation or pre-recorded media uploads without hardware permissions.

```bash
# Build and run both Streamlit UI (8501) and FastAPI Backend (8000)
docker compose up -d

# Inspect running containers
docker compose ps

# View service health logs
docker compose logs -f

# Gracefully terminate containers
docker compose down
```

---

## Configuration Guide (.env)

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `OBSERVOX_ENV` | `production` | Environment profile (`development`, `production`, `demo`). |
| `OBSERVOX_LOG_LEVEL` | `INFO` | Logging verbosity (`DEBUG`, `INFO`, `WARNING`, `ERROR`). |
| `STREAMLIT_PORT` | `8501` | Port for the Streamlit presentation tier. |
| `API_PORT` | `8000` | Port for the FastAPI backend REST tier. |
| `OBSERVOX_DATABASE_PATH` | `data/observox.db` | Local SQLite database location. |
| `REQUIRE_EXPLICIT_CONSENT` | `true` | Enforces instructor privacy consent confirmation. |
| `DATA_RETENTION_DAYS` | `30` | Default retention period for historical observations. |
| `CAMERA_INDEX` | `0` | Default camera device index. |
| `TARGET_FPS` | `15` | Target vision processing frame rate. |
| `TRACK_IOU_THRESHOLD` | `0.3` | IoU overlap threshold for spatial track re-association. |
| `AUDIO_SAMPLE_RATE` | `16000` | Resampling frequency for acoustic processing (Hz). |
| `AUDIO_RMS_THRESHOLD` | `0.015` | RMS amplitude threshold for speech detection. |
| `WEIGHT_VISUAL_PRESENCE` | `0.4` | Weight of visual presence in fusion scoring. |
| `WEIGHT_AUDIO_ACTIVITY` | `0.4` | Weight of acoustic speech energy in fusion scoring. |
| `WEIGHT_MOVEMENT` | `0.2` | Weight of physical motion displacement in fusion scoring. |
| `MIN_PRESENCE_PERCENTAGE` | `75.0` | Minimum presence % required for "Present" status. |

---

## Automated Testing Hierarchy

OBSERVOX maintains an exhaustive automated test hierarchy verified across **186 tests**:

```bash
# Run entire test suite
pytest -q

# Run critical scenario and failure-recovery tests (13 tests)
pytest tests/test_critical_scenarios.py -v

# Run UI and design system tests (8 tests)
pytest tests/test_ui_components.py -v

# Run MLOps registry and experiment tests
pytest tests/test_mlops.py -v

# Run End-to-End full pipeline lifecycle test
pytest tests/test_pipeline_e2e.py -v
```

### Critical Scenarios Verified:
- Missing camera or microphone hardware (graceful fallback).
- Corrupted audio/video recordings and malformed files.
- Process interruption and crash recovery without database corruption.
- Clock drift and late-arriving modality packets.
- Empty datasets and single-participant edge cases.
- Thread concurrency and transaction rollbacks.

---

## Troubleshooting & FAQ

### 1. Camera Access Error (`Could not connect to camera index 0`)
- **Windows:** Check *Settings $\to$ Privacy & Security $\to$ Camera* and ensure desktop applications have access.
- **macOS:** Grant Terminal or your IDE camera permissions under *System Settings $\to$ Privacy & Security $\to$ Camera*.
- **Linux:** Ensure your user belongs to the `video` group: `sudo usermod -aG video $USER`.

### 2. Audio Device Error (`PortAudio / libsndfile not found`)
- On Ubuntu/Debian, ensure PortAudio is installed: `sudo apt-get install portaudio19-dev`.
- On macOS, ensure Homebrew PortAudio is linked: `brew install portaudio && brew link portaudio`.

### 3. Port Conflict (`Port 8501 is already in use`)
- Change the port dynamically: `streamlit run app.py --server.port=8502`.
- Or specify `STREAMLIT_PORT=8502` in your `.env` file.

### 4. Model Weights Missing (`MediaPipe FaceDetector not initialized`)
- Ensure `models/blaze_face_short_range.task` exists locally. If absent, the application alerts you in the UI with a download command.

---

## Privacy, Ethics & Security Hardening

- **Zero Facial Embeddings:** No vector representations of student faces are computed, persisted, or compared against institutional photo databases.
- **Volatile Frame Disposal:** Frame arrays are held in RAM for $<66$ ms during inference and garbage-collected immediately.
- **Epistemic Integrity:** Does not attempt to detect student emotion, attentiveness, or psychological focus.
- **Teacher Agency:** All recommendations are advisory heuristics with human-in-the-loop override controls.
- **SQL Injection Prevention:** 100% of database interactions utilize parameterized prepared statements.
- **File Ingestion Hardening:** Uploaded files undergo MIME type verification, magic-byte header inspection, filename sanitization, and size caps.

---

## Contributing & Code of Conduct

We welcome academic collaborators and software engineers! Please review:
- [Contribution Guidelines](CONTRIBUTING.md)
- [Contributor Covenant Code of Conduct](CODE_OF_CONDUCT.md)
- [Demonstration & Video Presentation](docs/DEMONSTRATION.md)
- [Engineering Resume Presentation](docs/RESUME_ENTRY.md)

---

## License

This project is licensed under the terms of the [MIT License](LICENSE).
