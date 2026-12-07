# Engineering Walkthrough & Technical Interview Guide (`OBSERVOX v2.0.0`)

This guide captures key architectural decisions, empirical tradeoffs, privacy safeguards, and debugging stories directly observed in building **Multimodal Attendance & Engagement Agent (`OBSERVOX v2.0.0`)**.

---

## 1. Elevator Pitch (30 Seconds)

OBSERVOX is a local-first classroom intelligence and teacher-assisted attendance platform built with **Streamlit**, **FastAPI**, **MediaPipe**, **librosa/SciPy**, and **SQLite WAL**. It tracks anonymous spatial presence and acoustic activity on local hardware without storing facial embeddings or voiceprints, fuses multimodal signals with confidence reweighting, generates deterministic traceable pedagogical cues, and preserves human instructor authority through an immutable attendance correction audit ledger.

---

## 2. Core System Design & Architecture

### Why Separate Observed Presence Estimates from Confirmed Attendance?
- **Engineering Reason:** Computer vision detectors miss faces due to seating occlusion, head turns, or backlighting glare. Treating a raw detection ratio as authoritative attendance would falsely mark present students absent.
- **Implementation (`v003_v2_upgrades.py`, `AttendanceRepository.confirm_or_correct_attendance`):** Visual processing produces `Observed Presence Estimates` (`is_confirmed=0`), while explicit instructor reviews set `is_confirmed=1`, capture `confirmed_by`/`confirmed_at`, and append an immutable audit row to `attendance_corrections`.

### Why Two Deployment Modes (`is_demo` & `OBSERVOX_DEMO_MODE`)?
- **Problem:** A hosted public web portfolio (`Mode B`) must demonstrate end-to-end UX safely without webcam access, microphone exposure, or mixing synthetic demo trajectories with real classroom logs.
- **Solution:** `OBSERVOX_DEMO_MODE=true` invokes `assert_demo_mode_hardware_isolation()` to disable physical capture and uploaded video containers while keeping synthetic simulations active (`is_demo=1`). Private workstations (`Mode A`, `OBSERVOX_DEMO_MODE=false`) unlock local sensors while filtering synthetic vs. local records cleanly in SQLite (`idx_sessions_is_demo`).

### Why Confidence-Aware Multimodal Fusion?
- **Early/Late vs. Adaptive:** Static fusion breaks or produces misleading scores when a webcam goes dark or an HVAC vent clips a microphone.
- **Confidence-Aware Strategy (`MultimodalFusionEngine`):** Measures per-window blur variance, luminance, audio SNR dB, and clipping ratio. Under degraded conditions (`5_degraded_sensors`), it dynamically lowers signal confidence (`0.30` vs. `0.50` static) and down-weights degraded streams rather than crashing or reporting overconfident scores.

---

## 3. Privacy & Security Engineering Highlights

- **Biometric Isolation (`src/observox/privacy/controls.py`):** MediaPipe extracts relative coordinates `[x, y, w, h]` only. `validate_no_biometric_schema()` actively asserts schema columns exclude biometric terms (`face_embedding`, `voiceprint`, `emotion_label`).
- **Offline-First Model Execution:** `FaceDetectorWrapper` defaults to `allow_network_download=False`; weights are staged explicitly and SHA-256 verified via `scripts/setup_models.py`.
- **Untrusted Input Hardening (`src/observox/utils/security.py`):** `save_uploaded_file_chunked()` streams uploads in 1 MB chunks, inspects container magic bytes (`ftyp`, `RIFF`/`WAVE`, UTF-8/NUL checks), enforces byte caps (`500 MB` video / `100 MB` audio / `10 MB` CSV), and guarantees file unlinking on rejection or exception.
- **Secrets & Logs Hygiene:** `SecretRedactingFormatter` scrubs bearer tokens, passwords, and API keys from logs; FastAPI routes enforce PBKDF2-HMAC-SHA256 (`100k` iterations) credentials, HMAC-SHA256 bearer tokens, and RBAC dependencies.

---

## 4. Real Engineering Tradeoffs & Empirical Findings

1. **Simple 3-Sigma vs. Isolation Forest (`benchmark_master_results.json`):**
   - On synthetic univariate threshold anomalies, simple `3-Sigma` achieved **higher F1 (`0.8219` vs. `0.7595`)** and **~370x lower per-window latency (`0.60 us` vs. `222.57 us`)** than `IsolationForest`. Rather than forcing heavyweight ML everywhere, OBSERVOX keeps both selectable in Settings and uses deterministic threshold rules for its core teaching assistant.
2. **Logistic Regression vs. Random Forest Latency (`benchmark_master_results.json`):**
   - Both reached `96.5%` accuracy on the 200 held-out synthetic windows (`session-level` split), yet `LogisticRegression` ran in `0.87 ms/window` (`0.24 MB` RAM) while single-row `RandomForest` took `39.21 ms/window`, accounting for `42.5%` of total 60-minute simulation CPU time (`benchmark_performance_report.json`).
3. **ByteTrack vs. Greedy IoU (`benchmark_vision.py`):**
   - ByteTrack completely eliminated fragmentation during low-confidence head-turn occlusions (`3` tracks vs. `4` on Greedy IoU, `0` ID switches), at a CPU latency tradeoff (`1,819.5 FPS` vs. `8,518.3 FPS` on synthetic boxes) and showed a transient track split under exact crossing trajectories (`3` vs. `2`).
4. **Root-Causing Real Production Bugs During QA:**
   - **Startup Crash (`setup_logger`):** Found positional `Path` passed to `log_level` in `app.py` causing `.upper()` crash on boot.
   - **OS Dark Theme Clash:** Windows Dark Mode caused Streamlit BaseWeb widgets (`st.dataframe`, `st.selectbox`, headings) to render white-on-white or dark-on-light until explicit `[theme] base="light"` tokens were pinned in `.streamlit/config.toml` alongside synchronized `design_system.py` overrides.
   - **Constructor Drift (`assistant.py`):** `AppTest` click testing on the AI Teaching Assistant "Re-evaluate Context" action caught missing required positional arguments on `WindowActivityScore`.

---

## 5. Verification Strategy

- **Pytest + `AppTest` (`tests/`):** Unit, migration (`v001`–`v003`), API, security/privacy, script smoke, and full headless Streamlit `AppTest` coverage across all 11 workspaces and interactive teacher/settings workflows (`213 passed`, `84.52%` coverage).
- **CI/CD & Supply Chain:** Ruff linting (`0` errors), formatting checks, MyPy, `pip-audit` (`No known vulnerabilities found`), and Docker build verification workflows.
