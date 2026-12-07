# Empirical Benchmark Results (`OBSERVOX v2.0.0`)

All metrics below were measured by running `scripts/train.py`, `scripts/benchmark_performance.py`, and `scripts/run_all_benchmarks.py` directly on synthetic deterministic test fixtures. No live classroom video/audio from real students was used.

> **Important Epistemic & Scope Notice:** These figures characterize runtime latency, throughput, memory scaling, and classification separability on controlled synthetic fixtures. They do not measure real-world classroom pedagogical outcomes or student cognitive states.

---

## 1. Execution Environment

- **Operating System:** `Windows-10-10.0.26300-SP0`
- **Processor:** `Intel64 Family 6 Model 186 Stepping 2, GenuineIntel` (`12` logical cores)
- **Python Runtime:** `3.11.15`
- **Random Seed:** `42`
- **Primary Output Artifacts:** [`benchmark_master_results.json`](../../benchmark_master_results.json), [`benchmark_ml_results.json`](../../benchmark_ml_results.json), [`benchmark_performance_report.json`](../../benchmark_performance_report.json)

---

## 2. Computer Vision & Anonymous Tracking (`benchmark_vision.py`)

### 2.1 MediaPipe BlazeFace Inference vs. CLAHE Preprocessing (`50` frames, `640x480`)

| Configuration | Mean Frame Latency | Effective FPS | Notes |
|---|---|---|---|
| **Standard MediaPipe BlazeFace** | `11.42 ms` | `87.5 FPS` | Offline `blaze_face_short_range.task` |
| **Adaptive CLAHE + MediaPipe** | `16.45 ms` | `60.8 FPS` | `+5.03 ms` preprocessing overhead on dark frames |

### 2.2 Multi-Object Tracking Comparison (Greedy IoU vs. ByteTrack)

| Synthetic Scenario (100 Frames) | Expected Tracks | Baseline IoU (`FPS / Tracks / ID Sw.`) | ByteTrack (`FPS / Tracks / ID Sw.`) | Empirical Observation |
|---|---|---|---|---|
| **Multi-Participant Continuous (5 people)** | `5` | `4,196.8 FPS` / `5` / `0` | `1,180.2 FPS` / `5` / `0` | Both maintain exact track count cleanly |
| **Occlusion & Head-Turn (Confidence Drop)** | `3` | `8,518.3 FPS` / `4` / `1` | `1,819.5 FPS` / `3` / `0` | ByteTrack eliminates track fragmentation |
| **Crossing Paths (Spatial Proximity)** | `2` | `11,629.5 FPS` / `2` / `0` | `2,163.6 FPS` / `3` / `0` | ByteTrack two-stage matching split one transient crossing track (`3` vs `2`) |
| **Temporary Departure & Return (`12` frames absent)** | `2` | `11,823.4 FPS` / `3` / `1` | `2,504.9 FPS` / `3` / `0` | Absence (`12` frames) exceeded `max_inactive_frames=8`; ByteTrack avoided ID switches (`0` vs `1`) |

---

## 3. Acoustic Signal Processing & VAD (`benchmark_audio.py`)

Evaluated across `20.0`-second synthesized mono audio streams at `16 kHz`:

| Acoustic Scenario | Precision | Recall | F1-Score | Real-Time Factor | Throughput (`audio s / wall s`) | Peak Mem (`KB`) |
|---|---|---|---|---|---|---|
| **Clean Lecture Speech (15+ dB SNR)** | `95.45%` | `100.0%` | `0.9767` | `0.0400x` | `25.0x` | `3,793.8` |
| **Moderate Ambient Noise (10 dB SNR)** | `95.44%` | `100.0%` | `0.9767` | `0.0391x` | `25.5x` | `3,790.2` |
| **Challenging HVAC Noise (5 dB SNR)** | `95.97%` | `100.0%` | `0.9794` | `0.0381x` | `26.2x` | `3,790.1` |
| **Pure Classroom Quiet / Silence** | `100.0%` | `100.0%` | `1.0000` | `0.0423x` | `23.7x` | `3,790.0` |
| **Interactive Turn-Taking Discussion** | `92.54%` | `100.0%` | `0.9612` | `0.0422x` | `23.7x` | `3,789.7` |

- **Comprehensive Feature Extraction (`100` windows x `5.0s`):** `54.47 ms` per 5s window (`18.4` windows/sec, `91.8x` real-time).

---

## 4. Multimodal Synchronization & Fusion (`benchmark_fusion.py`)

Evaluated over `100` synchronized 5-second windows x `5` repeats per strategy:

| Scenario | Strategy | Mean Score ± SD | Confidence | Modality Agreement | Throughput (`win/s`) | Latency (`us`) |
|---|---|---|---|---|---|---|
| **Ideal Synchronized** | `early` | `62.0 ± 15.2` | `0.92` | `0.65` | `4,563` | `219.2` |
| **Ideal Synchronized** | `late` | `59.8 ± 13.9` | `0.92` | `0.65` | `4,914` | `203.5` |
| **Ideal Synchronized** | `confidence_aware` | `59.3 ± 14.8` | `0.93` | `0.65` | `4,758` | `210.2` |
| **Video Only** | `confidence_aware` | `72.7 ± 0.0` | `0.56` | `1.00` | `6,627` | `150.9` |
| **Audio Only** | `confidence_aware` | `75.0 ± 0.0` | `0.55` | `1.00` | `6,489` | `154.1` |
| **Degraded Sensors (Blur + Clipping)** | `early` / `late` / `conf_aware` | `64.5` / `62.0` / `65.6` | `0.50` / `0.50` / `0.30` | `0.75` | `5,667` / `5,401` / `4,857` | `176.5` / `185.1` / `205.9` |

`confidence_aware` preserves scoring stability on single-modality feeds without crashing and appropriately lowers reported confidence (`0.30` vs `0.50`) under blurred + clipped inputs.

---

## 5. Optional ML Classifier & Anomaly Benchmarks (`train.py` & `run_all_benchmarks.py`)

Dataset configuration: `25` synthetic sessions x `40` windows (`1,000` total windows), split strictly at the session level into `640` training (`16` sessions), `160` validation (`4` sessions), and `200` held-out test (`5` sessions) windows.

### 5.1 5-Fold Session-Level GroupKFold Cross-Validation (`train.py`)

| Architecture | CV Mean Accuracy ± SD | CV Mean Macro-F1 ± SD |
|---|---|---|
| **Logistic Regression** | `95.0% ± 1.0%` | `87.2% ± 4.0%` |
| **Random Forest** | `95.9% ± 0.8%` | `89.2% ± 2.2%` |
| **Gradient Boosting** | `96.8% ± 1.2%` | `91.3% ± 3.6%` |

### 5.2 Held-Out Test Comparison (`benchmark_master_results.json`)

| Classifier | Test Accuracy | Macro Precision | Macro Recall | Macro F1 | Single-Window Latency (`us`) | Peak RAM (`MB`) |
|---|---|---|---|---|---|---|
| **Logistic Regression** | `96.5%` | `96.89%` | `95.82%` | `0.9626` | `872.8` (`0.87 ms`) | `0.24` |
| **Random Forest** | `96.5%` | `97.32%` | `95.71%` | `0.9642` | `39,213.9` (`39.21 ms`) | `0.40` |
| **Gradient Boosting** | `96.0%` | `96.10%` | `94.99%` | `0.9544` | `50,120.6` (`50.12 ms`) | `1.62` |

### 5.3 Anomaly Detection Comparison (`benchmark_master_results.json`)

| Detector | Accuracy | Precision | Recall | F1-Score | Latency (`us/window`) |
|---|---|---|---|---|---|
| **Baseline 3-Sigma Rule** | `93.5%` | `69.77%` | `100.0%` | `0.8219` | `0.60` |
| **Isolation Forest** | `90.5%` | `61.22%` | `100.0%` | `0.7595` | `222.57` |

**Honest Tradeoff Finding:** On the synthesized threshold-outlier fixture, simple univariate `3-Sigma` anomaly detection achieved higher precision (`69.77%` vs `61.22%`) and higher F1 (`0.8219` vs `0.7595`) with orders-of-magnitude lower latency (`0.60 us` vs `222.57 us`), whereas `LogisticRegression` matched `RandomForest` accuracy (`96.5%`) at ~45x lower per-window inference latency (`0.87 ms` vs `39.21 ms`). Both strategies remain selectable in OBSERVOX settings.

---

## 6. End-to-End Pipeline Scaling & Bottlenecks (`benchmark_performance_report.json`)

Simulated end-to-end streaming across vision tracking (`10 FPS`), 5s audio VAD, synchronization/fusion, single-window ML classification (`RandomForest`), and SQLite WAL batch persistence:

| Session Duration | Simulated Windows | Wall Time (`s`) | Real-Time Speedup | Effective FPS | Peak Traced RAM (`MB`) |
|---|---|---|---|---|---|
| **15 Minutes** (`900s`) | `180` | `20.27s` | `44.4x` | `444.0 FPS` | `12.51 MB` |
| **30 Minutes** (`1,800s`) | `360` | `37.57s` | `47.9x` | `479.1 FPS` | `23.45 MB` |
| **60 Minutes** (`3,600s`) | `720` | `92.17s` | `39.1x` | `390.6 FPS` | `45.28 MB` |

### 60-Minute Subsystem CPU Breakdown

| Subsystem | Share (%) | Mean Latency (`ms`) | P50 (`ms`) | P95 (`ms`) | P99 (`ms`) |
|---|---|---|---|---|---|
| **`ml_inference` (RandomForest single-row)** | `42.5%` | `49.36` | `40.72` | `86.76` | `238.19` |
| **`vision_tracking` (ByteTrack frame step)** | `35.7%` | `0.83` | `0.62` | `1.56` | `5.86` |
| **`db_persistence` (SQLite WAL batch)** | `17.0%` | `19.73` | `16.87` | `39.75` | `62.40` |
| **`fusion_synchronization`** | `3.0%` | `3.52` | `2.65` | `7.55` | `18.76` |
| **`audio_vad`** | `1.8%` | `2.11` | `1.56` | `4.20` | `11.53` |
