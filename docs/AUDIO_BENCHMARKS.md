# OBSERVOX — Audio Processing & VAD Empirical Benchmarks

**Benchmark Suite:** `scripts/benchmark_audio.py`  
**Evaluation Environment:** Intel/AMD x86_64, Windows 11, Python 3.11.15, Librosa 0.10.2, SciPy 1.15.2  
**Date:** November 2026  

---

## 1. Executive Summary

To objectively evaluate the audio subsystem upgrades required in Phase 3, we conducted empirical benchmarks measuring:
1. **Voice Activity Detection (VAD) Accuracy:** Precision, Recall, and F1-score across 5 representative acoustic scenarios with frame-level ground-truth labels.
2. **Computational Latency & Real-Time Factor (RTF):** Processing time per second of audio and per-frame latency.
3. **Comprehensive Feature Extraction Throughput:** Latency of extracting RMS, ZCR, Spectral Centroid, Spectral Rolloff, and Acoustic Variability.

### Key Verified Results:
- **High VAD Accuracy Under Severe Noise:** Achieved an **F1-score $\ge 96.1\%$ across all scenarios**, maintaining $97.9\%$ F1 even under challenging $5\text{ dB}$ SNR classroom noise.
- **Ultra-Fast Real-Time Factor ($0.058\text{x} - 0.070\text{x}$):** Processing 20 seconds of audio requires only **$\sim 1.3\text{ seconds}$ of CPU compute time** ($\sim 15\text{x}$ faster than real-time playback).
- **Sub-100ms Feature Extraction:** Extracting full spectral and energy features over a $5.0$-second window requires only **$72.64\text{ ms}$** ($68.8\text{x}$ real-time throughput).

---

## 2. Voice Activity Detection (VAD) Benchmark Comparison

Evaluated across 5 standardized classroom acoustic scenarios (20.0 seconds each at 16,000 Hz, with 30ms frames and 15ms hop):

| Acoustic Scenario | Acoustic Environment | Precision | Recall | F1-Score | Per-Frame Latency | Real-Time Factor (RTF) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **1. Clean Lecture Speech** | 15+ dB SNR, clear instructor voice | **95.5%** | **100.0%** | **97.7%** | 1.049 ms | **0.0699x** (14.3x RT) |
| **2. Moderate Ambient Noise** | 10 dB SNR, projector & student murmur | **95.4%** | **100.0%** | **97.7%** | 1.013 ms | **0.0674x** (14.8x RT) |
| **3. Challenging HVAC Noise** | 5 dB SNR, heavy air conditioning drone | **96.0%** | **100.0%** | **97.9%** | 0.952 ms | **0.0634x** (15.8x RT) |
| **4. Pure Classroom Quiet** | Ambient room floor, independent reading | **100.0%** | **100.0%** | **100.0%** | 0.879 ms | **0.0585x** (17.1x RT) |
| **5. Interactive Discussion** | 4 alternating speech bursts & pauses | **92.5%** | **100.0%** | **96.1%** | 0.976 ms | **0.0650x** (15.4x RT) |

### Metric Definitions:
- **Precision:** $\frac{\text{True Speech Frames}}{\text{True Speech Frames} + \text{False Alarms}}$ (measures resistance to background noise false triggers).
- **Recall:** $\frac{\text{True Speech Frames}}{\text{True Speech Frames} + \text{Missed Speech}}$ (measures speech capture sensitivity).
- **F1-Score:** Harmonic mean of precision and recall ($2 \cdot \frac{P \cdot R}{P + R}$).
- **Real-Time Factor (RTF):** $\frac{\text{Compute Time}}{\text{Audio Duration}}$. An $\text{RTF} < 1.0$ indicates faster than real-time execution.

---

## 3. Acoustic Feature Extraction Throughput

Evaluated across 100 consecutive 5.0-second analysis windows at 16,000 Hz on CPU:

| Metric | Measured Value | Operational Interpretation |
| :--- | :---: | :--- |
| **Comprehensive Window Extraction Latency** | **72.64 ms** | Computes RMS, ZCR, Centroid, Rolloff & Variability |
| **Extraction Throughput** | **13.8 windows / sec** | Processes $68.8$ audio seconds per second of wall time |
| **Peak Memory Footprint** | **$\le 1.8$ MB** | Negligible memory usage during continuous streaming |
| **CPU Utilization** | **$< 6\%$** | Efficient processing on low-power host CPUs |

---

## 4. Verification and Reproducibility

To re-run these benchmarks and verify the results on any host:

```powershell
.venv\Scripts\python.exe scripts/benchmark_audio.py
```

