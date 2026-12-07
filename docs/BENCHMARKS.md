# Empirical Benchmarks & Performance Profiling (`OBSERVOX v2.0.0`)

This document summarizes reproducible evaluation across OBSERVOX's vision, audio, multimodal fusion, ML, and database subsystems.

> Full raw measurements, host specifications, sample counts, and nuanced tradeoffs are documented in [`docs/benchmarks/BENCHMARK_RESULTS.md`](benchmarks/BENCHMARK_RESULTS.md) and stored as machine-readable JSON in [`benchmark_master_results.json`](../benchmark_master_results.json) and [`benchmark_performance_report.json`](../benchmark_performance_report.json).

```mermaid
flowchart LR
    subgraph Vision["Vision & Tracking"]
        V1["MediaPipe Standard: 11.42 ms (87.5 FPS)"] --> V2["MediaPipe + CLAHE: 16.45 ms (60.8 FPS)"]
        V3["ByteTrack: 0 ID switches across occlusion & departures"]
    end

    subgraph Audio["Audio & Spectral VAD"]
        A1["5-Scenario VAD F1: 0.961 - 1.000 (0.038x - 0.042x RTF)"] --> A2["Feature Extraction: 54.47 ms / 5s window (91.8x RT)"]
    end

    subgraph Runtime["60-Min End-to-End Scaling"]
        R1["720 Windows / 36,000 Frames in 92.17s (39.1x Real-Time)"] --> R2["45.28 MB Peak Traced RAM"]
    end
```

---

## Summary Benchmark Table (Verified Local Run — Python 3.11.15, Windows, 12 Logical Cores)

| Component | Baseline / Comparator | Measured Result | Reference File |
|---|---|---|---|
| **Face Detection** | Standard MediaPipe vs. +CLAHE | `11.42 ms` (`87.5 FPS`) vs. `16.45 ms` (`60.8 FPS`) | `benchmark_master_results.json` |
| **Object Tracking** | Greedy IoU vs. ByteTrack (`Occlusion`) | Baseline `4` tracks (`1` ID sw.) vs. ByteTrack `3` tracks (`0` ID sw.) | `benchmark_master_results.json` |
| **Voice Activity Detection** | Multi-feature VAD (`5` acoustic regimes) | F1 `0.9612` (`Interactive`) to `0.9794` (`5 dB SNR`) at `~25x` real-time | `benchmark_master_results.json` |
| **Audio Feature Extraction** | `100` windows x `5.0s` | `54.47 ms/window` (`91.8x` real-time speed) | `benchmark_master_results.json` |
| **Multimodal Fusion** | `early` vs. `late` vs. `confidence_aware` | `4,563 - 8,727 win/s`; `confidence_aware` degrades confidence safely on noisy/single-sensor feeds | `benchmark_master_results.json` |
| **Activity Classification** | `LogReg` vs. `RandomForest` vs. `GradientBoosting` | Test Acc `96.5%` / `96.5%` / `96.0%`; `LogReg` runs ~45x faster (`0.87 ms` vs `39.21 ms` single-window) | `benchmark_master_results.json` |
| **Anomaly Detection** | `3-Sigma Rule` vs. `IsolationForest` | `3-Sigma` F1 `0.8219` (`0.60 us`) vs. `IsolationForest` F1 `0.7595` (`222.57 us`) on synthetic outliers | `benchmark_master_results.json` |
| **60-Min Session Scaling** | `3,600s` simulated (`720` windows) | `92.17s` wall time (`39.1x` real-time), `390.6 FPS`, `45.28 MB` Peak RAM | `benchmark_performance_report.json` |

---

## Reproducing Benchmarks Locally

```bash
python scripts/train.py --model-type random_forest --num-sessions 25 --windows-per-session 40
python scripts/run_all_benchmarks.py --output-json benchmark_master_results.json
python scripts/benchmark_performance.py --output benchmark_performance_report.json
```
