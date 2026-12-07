# Contributing to OBSERVOX

Thank you for your interest in contributing to **OBSERVOX**! We welcome contributions from researchers, software engineers, DevOps specialists, and educators.

OBSERVOX is dedicated to **privacy-preserving classroom presence verification, synchronized multimodal feature fusion, and explainable pedagogical intelligence**.

---

## 1. Code of Conduct

All contributors and participants are expected to adhere to our [Code of Conduct](CODE_OF_CONDUCT.md). We are committed to providing a welcoming, inclusive, and harassment-free environment for all collaborators.

---

## 2. Core Ethical & Engineering Principles

Before contributing code, please review our foundational commitments:

1. **Epistemic Integrity:** Never present physical classroom movement or acoustic activity as a direct measurement of internal cognitive attention, mental comprehension, or emotion. Always frame metrics as observable physical activity proxies.
2. **Zero Cloud Telemetry:** All raw video frames and audio signals must process locally in-memory. Never introduce third-party cloud analytics, biometric facial recognition against identity databases, or telemetry beacons.
3. **Reproducibility & Test Coverage:** All new features or algorithmic changes must be accompanied by unit tests, integration tests, or empirical benchmarks.
4. **No Biometric Enrollment:** Ephemeral spatial tracking IDs (`#P_1`, `#P_2`) must remain strictly decoupled from verified student identities unless mapped manually by the instructor.

---

## 3. Local Development Setup

### Prerequisites

- **Python:** 3.11.x (recommended)
- **Git**
- **FFmpeg & PortAudio:** Required for multimedia audio/video decoding
  - **Ubuntu/Debian:** `sudo apt-get install ffmpeg portaudio19-dev libgl1`
  - **macOS:** `brew install ffmpeg portaudio`
  - **Windows:** Pre-built binaries or via Conda

### Step-by-Step Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/your-org/observox.git
   cd observox
   ```

2. **Create and activate a virtual environment:**
   ```bash
   # Linux / macOS
   python3 -m venv .venv
   source .venv/bin/activate

   # Windows PowerShell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. **Configure environment:**
   ```bash
   cp .env.example .env
   ```

5. **Run the automated test suite:**
   ```bash
   pytest -q
   ```
   *All tests should pass before making modifications.*

---

## 4. Coding Standards

- **Formatting & Style:** Follow PEP 8 guidelines. Line length is capped at 100 characters.
- **Type Annotations:** Strictly annotate all function signatures, parameters, and return types (`from __future__ import annotations`).
- **Docstrings:** Use Google-style docstrings for all modules, classes, and public methods.
- **Parameterized SQL:** Never use string formatting or f-strings to construct SQL queries. Use parameterized prepared statements (`?` in SQLite or `%s` in Postgres).
- **Graceful Error Handling:** Do not expose internal database errors or secret keys in user-facing exceptions or API error responses.

---

## 5. Pull Request Process

1. **Create a feature branch:**
   ```bash
   git checkout -b feat/your-feature-name
   ```
2. **Follow Conventional Commits:**
   - `feat:` A new feature or subsystem enhancement.
   - `fix:` A bug fix.
   - `docs:` Documentation changes only.
   - `test:` Adding missing tests or correcting existing tests.
   - `refactor:` Code change that neither fixes a bug nor adds a feature.
   - `perf:` A code change that improves performance or latency.
3. **Verify tests and linting:**
   ```bash
   pytest -v
   ```
4. **Submit your Pull Request:**
   - Provide a clear, structured description of the changes.
   - Reference any related issues.
   - Ensure CI/CD GitHub Actions pass.

---

## 6. Security Vulnerability Reporting

If you discover a security vulnerability or privacy concern, please **do not** open a public issue. Instead, report it privately according to our [Security Policy](docs/SECURITY.md) or email `security@observox.dev`.

