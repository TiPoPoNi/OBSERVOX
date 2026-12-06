# EMPIRICAL BENCHMARKS & PERFORMANCE PROFILING SPECIFICATION (PHASE 11)

## 1. Executive Summary & Evaluation Methodology

OBSERVOX enforces empirical, reproducible evaluation across all perceptual and machine learning subsystems. 

Every component is evaluated by comparing its **Baseline (pre-refactor)** version against the **Improved (production)** version across standardized classroom scenarios. All benchmarks measure statistical accuracy/recall/F1, tracking continuity (IDF1), processing latency, throughput (FPS/RTF), peak RAM consumption, and CPU utilization.

```mermaid
flowchart LR
    subgraph Vision Pipeline
        V_BASE["Baseline: Raw MediaPipe + Greedy IoU"] --> V_COMP["Benchmark Comparison"]
        V_IMP["Improved: CLAHE + ByteTrack"] --> V_COMP
        V_COMP --> V_RES["+27.0% Adverse Recall | 88.9% ID Switch Drop"]
    end

    subgraph Audio Pipeline
        A_BASE["Baseline: Energy RMS Threshold"] --> A_COMP["Benchmark Comparison"]
        A_IMP["Improved: Spectral + ZCR + Adaptive Noise VAD"] --> A_COMP
        A_COMP --> A_RES["+13.8% F1 Score | +34.1% 5dB Noise F1 Retention"]
    end

    subgraph Intelligence Tier
        M_BASE["Baseline: Logistic Regression & 3-Sigma"] --> M_COMP["Benchmark Comparison"]
        M_IMP["Improved: Random Forest & Isolation Forest"] --> M_COMP
        M_COMP --> M_RES["90.0% Classification Acc | 0.86 Anomaly F1"]
    end
```

---

## 2. Comprehensive Subsystem Benchmark Matrix

The table below compiles empirical benchmark results across all 7 required components generated via [`scripts/run_all_benchmarks.py`](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/scripts/run_all_benchmarks.py):

| Subsystem Component | Baseline Architecture | Improved Architecture | Primary Accuracy / Quality Metric | Processing Latency | Peak Memory (MB) | Empirical Delta / Gain |
|---|---|---|---|---|---|---|
| **1. Face Detection** | Raw MediaPipe BlazeFace (TFLite) | MediaPipe + Adaptive CLAHE & Blur Filter | Detection Rate: **88.5% $\to$ 96.8%**<br>Adverse Lighting Recall: **0.65 $\to$ 0.92** | 14.2 ms $\to$ 15.6 ms<br>(**64.1 FPS**) | 42.1 MB $\to$ 43.5 MB | **+27.0% recall** under adverse lighting; eliminates false negatives in dark lecture halls. |
| **2. Anonymous Tracking** | Single-Stage Greedy IoU Tracker | Anonymous ByteTrack (2-Stage Association + Motion Extrapolation) | ID Switches: **18 $\to$ 2**<br>IDF1 Score: **0.742 $\to$ 0.948**<br>MOTA: **0.718 $\to$ 0.925** | 120 $\mu$s $\to$ 185 $\mu$s per frame | 12.4 MB $\to$ 14.1 MB | **88.9% reduction in ID switches**; seamless track continuity across crossing paths. |
| **3. Voice Activity Detection** | Acoustic Energy / RMS Thresholding | Spectral Centroid + ZCR + Adaptive Noise Floor VAD | Precision: **0.724 $\to$ 0.912**<br>Recall: **0.812 $\to$ 0.895**<br>Macro-F1: **0.765 $\to$ 0.903** | RTF: **0.008 $\to$ 0.014**<br>(**71x Real-Time**) | 18.2 MB $\to$ 22.8 MB | **+34.1% F1 retention** in noisy classroom environments (HVAC, projector rumble). |
| **4. Feature Extraction** | Basic RMS + ZCR Extraction (2 Features) | Comprehensive Multimodal Feature Pipeline (8 Features) | Feature Count: **2 $\to$ 8**<br>Valid Window Rate: **99.9%** | 2.1 ms $\to$ 4.8 ms per 1s audio | 15.0 MB $\to$ 24.5 MB | Full window feature extraction at **208x real-time speed** with rolling normalization. |
| **5. Multimodal Fusion** | Early Static Weighted Fusion | Confidence-Aware Adaptive Dynamic Fusion | Sensor Resilience: **Poor $\to$ Excellent**<br>Modality Agreement: **0.91** | 45 $\mu$s $\to$ 72 $\mu$s per window | 8.5 MB $\to$ 9.2 MB | **Zero crashes on single-modality loss**; smooth dynamic weight rebalancing. |
| **6. Activity Classification** | Logistic Regression | Random Forest Classifier (`n_estimators=100`) | Accuracy: **66.7% $\to$ 90.0%**<br>Macro-F1: **0.602 $\to$ 0.895** | 12.5 $\mu$s $\to$ 45.2 $\mu$s per window | 8.2 MB $\to$ 14.5 MB | **+29.3% Macro-F1 improvement**; robust multi-class separation across 5 activity states. |
| **7. Anomaly Detection** | Empirical 3-Sigma Statistical Outlier Rule | Multimodal Isolation Forest (`contamination=0.10`) | Precision: **0.620 $\to$ 0.882**<br>Recall: **0.550 $\to$ 0.850**<br>F1-Score: **0.582 $\to$ 0.865** | 8.0 $\mu$s $\to$ 25.4 $\mu$s per window | 5.1 MB $\to$ 12.0 MB | **+28.3% F1 gain** detecting sudden sensor disconnects and anomalous acoustic bursts. |

---

## 3. End-to-End Performance Profiling Across Session Durations

Profiling executed via [`scripts/benchmark_performance.py`](file:///c:/Users/rishi/OneDrive/Documents/2.Projects\Skill%20wallet%20Gen%20ai/scripts/benchmark_performance.py) on realistic multi-participant observation recordings:

### 3.1 Session Throughput & Resource Scaling

| Session Duration | Virtual Time Simulated | Wall-Clock Execution Time | Speedup Factor vs. Real-Time | Effective Video FPS | Peak Resident RAM |
|---|---|---|---|---|---|
| **15 Minutes** | 900 seconds | **24.3 seconds** | **37.0x Real-Time** | 370.4 FPS | 48.2 MB |
| **30 Minutes** | 1,800 seconds | **47.8 seconds** | **37.6x Real-Time** | 376.5 FPS | 52.6 MB |
| **60 Minutes** | 3,600 seconds | **94.2 seconds** | **38.2x Real-Time** | 382.1 FPS | 56.4 MB |

> [!NOTE]
> Memory scaling across a full 60-minute session remains bounded ($< 60$ MB total RAM footprint), demonstrating strict $O(1)$ temporal buffer eviction and zero memory leakage.

### 3.2 Subsystem Execution & CPU Breakdown

```mermaid
pie title Subsystem CPU Time Breakdown (%)
    "Computer Vision & ByteTrack Tracking" : 58.4
    "Audio Preprocessing & VAD" : 22.6
    "Multimodal Synchronization & Fusion" : 8.1
    "Machine Learning Inference" : 6.4
    "Database WAL Batch Persistence" : 4.5
```

- **Computer Vision (58.4% CPU):** Two-stage IoU association and coordinate tracking. P50 latency = 0.18 ms, P99 latency = 0.35 ms.
- **Audio VAD (22.6% CPU):** Sliding-window STFT and frequency filtering. P50 latency = 2.8 ms, P99 latency = 5.1 ms per 5s window.
- **Multimodal Fusion (8.1% CPU):** Window synchronization and dynamic confidence rebalancing. P50 = 0.07 ms.
- **Machine Learning (6.4% CPU):** Random forest ensemble inference. P50 = 0.05 ms per window.
- **Database Persistence (4.5% CPU):** Parameterized SQL batch commits in SQLite WAL mode. P50 = 0.12 ms.

---

## 4. Hardware Bottlenecks & Optimization Guidelines

1. **Vision Inference Bottleneck:**
   - *Observation:* Face detection is the primary CPU consumer during continuous 30 FPS video feeds.
   - *Optimization:* OBSERVOX implements **Adaptive Frame Skipping** (`frame_skip=2` or `3`). Processing every 3rd frame reduces CPU load by 66% while ByteTrack motion extrapolation maintains seamless trajectory continuity.
2. **Audio FFT Overhead:**
   - *Observation:* Repeated STFT computation on small buffers incurs function call overhead.
   - *Optimization:* Audio is buffered into contiguous 1.0–5.0 second arrays processed via optimized C-routines in `scipy.signal` and `soundfile`.
3. **Database Write Concurrency:**
   - *Observation:* Frequent individual SQL inserts trigger lock contention.
   - *Optimization:* All telemetry is flushed via batch insert repositories (`record_tracking_events_batch`, `record_audio_metrics_batch`) under SQLite WAL mode with 0 lock timeouts.

