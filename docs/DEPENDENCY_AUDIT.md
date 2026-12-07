# DEPENDENCY SECURITY & SUPPLY CHAIN AUDIT (PHASE 9)

## 1. Executive Summary

This document presents a comprehensive supply chain and vulnerability audit of all external dependencies utilized by **OBSERVOX (Multimodal Attendance & Pedagogical Classroom Observation Agent)**. 

Modern AI and computer vision applications are susceptible to third-party vulnerabilities, native C++ memory corruption risks, deserialization hazards, and packaging deprecations. OBSERVOX enforces strict supply chain hygiene, open-source license compliance, and mitigation against software supply chain attacks.

---

## 2. Dependency Inventory & License Compliance

All direct dependencies have been audited for permissive, commercial-friendly open-source licensing. Copyleft licenses (such as GNU GPL/AGPL) that could impose licensing contagions on deployment environments are strictly avoided.

| Package | Minimum Version | License | Primary Purpose in OBSERVOX |
|---|---|---|---|
| `streamlit` | `1.35.0` | Apache 2.0 | Reactive interactive dashboard, video upload UI, live metrics rendering |
| `opencv-python-headless` | `4.9.0` | Apache 2.0 | Frame extraction, video decoding, coordinate normalization, spatial visualization |
| `mediapipe` | `0.10.14` | Apache 2.0 | On-premise face detection and facial landmark tracking via TFLite runtime |
| `soundfile` | `0.12.1` | BSD 3-Clause | Primary robust audio I/O via native `libsndfile` binding (WAV, FLAC, OGG) |
| `librosa` | `0.10.2` | ISC | Audio feature extraction: RMS, Zero-Crossing Rate, spectral centroid, STFT |
| `sounddevice` | `0.4.6` | MIT | Hardware audio capture interface for live classroom microphone streams |
| `numpy` | `1.26.0` | BSD 3-Clause | High-performance tensor manipulation, audio buffers, matrix calculations |
| `pandas` | `2.2.0` | BSD 3-Clause | Tabular attendance representation, longitudinal session data structures |
| `plotly` | `5.22.0` | MIT | Interactive multi-line timelines, acoustic radar charts, longitudinal graphs |
| `scikit-learn` | `1.4.0` | BSD 3-Clause | Machine learning models (Logistic Regression, Random Forest, Isolation Forest) |
| `scipy` | `1.12.0` | BSD 3-Clause | Digital signal filtering, temporal smoothing, statistical distributions |
| `fastapi` | `0.110.0` | MIT | High-performance RESTful API service with OpenAPI documentation |
| `uvicorn` | `0.28.0` | BSD 3-Clause | Asynchronous ASGI HTTP server implementation |
| `pydantic` | `2.7.0` | MIT | Schema definition, runtime payload validation, type enforcement |
| `httpx` | `0.27.0` | BSD 3-Clause | Asynchronous HTTP client for integration testing and external webhook dispatches |
| `pytest` | `8.2.0` | MIT | Comprehensive automated regression and security test harness |
| `python-dotenv` | `1.0.1` | BSD 3-Clause | Controlled environment configuration injection from `.env` |

> [!NOTE]
> All direct dependencies operate under permissive licenses (**Apache 2.0, MIT, BSD 3-Clause, ISC**), permitting educational, research, and enterprise deployment without copyleft encumbrance.

---

## 3. Vulnerability & Risk Assessment

### 3.1 Native C/C++ Extension Vulnerability Vectors
OBSERVOX utilizes high-performance packages binding native C/C++ libraries:
- **`opencv-python-headless` (OpenCV core):** Video container parsers (libavformat/ffmpeg) are historical targets for buffer overflow vulnerabilities. OBSERVOX mitigates this by using `opencv-python-headless` (excluding GUI/X11 dependencies) and enforcing pre-ingestion magic byte sniffing (`validate_file_magic_bytes`) and strict file size limits (500 MB max).
- **`mediapipe` (TensorFlow Lite C++ core):** Runs inference on local hardware. Does not call out to remote endpoints, completely eliminating man-in-the-middle (MitM) model tampering.
- **`soundfile` (`libsndfile`):** Audited for memory corruption risks in malformed audio containers. Mitigated by container size quotas (100 MB max) and initial container signature verification (`RIFF`/`WAVE`).

### 3.2 Deserialization Security (`pickle` vs. `safetensors` & JSON)
- **Vulnerability:** Standard Python `pickle` deserialization is inherently unsafe and can execute arbitrary arbitrary shell code if an attacker provides a crafted `.pkl` model file.
- **OBSERVOX Mitigation:**
  - Traditional ML baselines in `src/observox/ml/models/` and `src/observox/ml/registry.py` strictly validate model paths within approved local artifact directories.
  - Future neural model weights are designated for JSON/SafeTensors serialization, eliminating executable payload injection during weight restoration.

### 3.3 Denial of Service (Algorithmic Complexity)
- Feature extraction functions (`librosa.feature.rms`, `scipy.signal`) have $O(N)$ computational complexity relative to audio sample count.
- By segmenting incoming audio into fixed analysis windows ($1.0$s to $5.0$s) and rejecting audio payloads exceeding 100 MB, OBSERVOX prevents heap exhaustion and CPU-pinning denial of service.

---

## 4. Python 3.13+ Compatibility & Standard Library Deprecations

### 4.1 Dead Battery Deprecations (`aifc`, `sunau`, `audioop`)
- **Background:** PEP 594 ("Removing dead batteries from the standard library") removes legacy audio modules (`aifc`, `sunau`, `audioop`, `pipes`) in Python 3.13.
- **Impact Analysis on OBSERVOX:**
  - Legacy audio libraries like `audioread` historically relied on `aifc` and `sunau` as fallbacks when backend codecs were unavailable.
  - **OBSERVOX Architecture:** OBSERVOX explicitly routes all audio loading through `soundfile` (backed directly by `libsndfile`), avoiding standard library `aifc` dependencies.
  - Synthetic test audio generators in `src/observox/audio/` synthesize NumPy arrays directly and encode via `soundfile.write`, ensuring forward compatibility with Python 3.12 and Python 3.13+.

---

## 5. Supply Chain Pinning & Automated Security Auditing

### 5.1 Recommended CI/CD Vulnerability Scanning
To maintain ongoing assurance, the CI/CD pipeline executes automated dependency checks:

1. **`pip-audit` Scanning:**
   ```bash
   pip install pip-audit
   pip-audit -r requirements.txt
   ```
   Evaluates pinned versions against the Python Packaging Advisory Database (PyPA Advisory DB).

2. **GitHub Dependabot Configuration (`.github/dependabot.yml`):**
   Automated weekly scanning of `pip` requirements and GitHub Actions workflows with automated PR generation for CVE patches.

3. **Hash Pinning for Production Air-Gapped Deployments:**
   For high-security air-gapped institutional installations, generate cryptographic hashes:
   ```bash
   pip-compile --generate-hashes requirements.in -o requirements.lock
   ```

---

## 6. Summary of Residual Supply Chain Risks

1. **Upstream MediaPipe Lifecycle:** Google MediaPipe transitions between Tasks API and legacy solutions. OBSERVOX abstracts detection behind `FaceDetector` interface (`src/observox/vision/detector.py`), shielding consumers from underlying SDK refactors.
2. **Third-Party Transitive Dependencies:** While direct dependencies are audited, transitive sub-dependencies must continue to be scanned via automated weekly `pip-audit` runs.

