# OBSERVOX — Intelligent Audio Processing Engine Documentation

**Subsystem:** Audio Preprocessing, Voice Activity Detection, Feature Extraction & Quality Monitoring  
**Status:** Implemented & Verified (Phase 3 Upgrade)  
**Version:** 2.0.0  
**Engineers:** Senior Audio Signal Processing & Machine Learning Engineers  
**Date:** November 2026  

---

## 1. Overview and Privacy Principles

The OBSERVOX Audio Engine provides real-time, privacy-first acoustic analysis of classroom environments. It extracts physical and spectral features to quantify classroom discussion dynamics, ambient noise levels, and conversational turn opportunities.

### Fundamental Privacy Guarantees:
1. **No Speech-to-Text or Transcription Without Explicit Consent:** The system processes acoustic waveforms and spectral energy only. It does not transcribe verbal spoken content or generate linguistic transcripts.
2. **No Speaker Identification or Voiceprinting:** The engine detects *whether* speech activity is occurring, but never attempts to identify *who* is speaking or build biometric voiceprints.
3. **Ephemeral Audio Processing:** Audio buffers processed from live microphones or uploaded video files are analyzed in memory across short-time frames and discarded. Raw audio files are never persisted to disk or sent to third-party cloud services.

---

## 2. Audio Processing Architecture

```
┌────────────────────────────────────────────────────────────────────────┐
│                   Input Audio Stream (WAV, Mic, Video)                 │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ Raw PCM / Multi-channel Audio
┌───────────────────────────────────▼────────────────────────────────────┐
│                    Audio Preprocessing (preprocessing.py)              │
│  - Format & extension validation (WAV, MP3, AAC, FLAC, OGG, etc.)      │
│  - Channel normalization: multi-channel to mono float32                │
│  - Resampling to standard 16,000 Hz via polyphase rational filter      │
│  - NaN/Inf sanitization, DC offset removal & amplitude clamping        │
│  - Digital clipping detection (peaks >= 0.99)                          │
│  - 10th percentile ambient noise floor estimation                      │
└───────────────────┬────────────────────────────────┬───────────────────┘
                    │                                │
┌───────────────────▼───────────────┐ ┌──────────────▼───────────────────┐
│ Voice Activity Detection (vad.py) │ │ Spectral & Energy Features        │
│ - Sub-band energy (300-3400 Hz)   │ │  (features.py)                   │
│ - Short-time dynamic thresholding │ │ - RMS Energy (linear & dB)       │
│ - Zero-Crossing Rate scoring      │ │ - Zero-Crossing Rate (ZCR)       │
│ - Hangover smoothing (bridges     │ │ - Spectral Centroid (Hz)         │
│   intra-word stop consonants)     │ │ - Spectral Rolloff (85% cutoff)  │
│ - Discrete speech segments output │ │ - MFCCs (13 cepstral bands)      │
│   (start, end, duration, conf)    │ │ - Acoustic Variability (RMS std) │
└───────────────────┬───────────────┘ └──────────────┬───────────────────┘
                    │                                │
┌───────────────────▼────────────────────────────────▼───────────────────┐
│               Discussion & Quality Synthesizer (analyzer.py)           │
│  - DiscussionActivityAnalyzer: turn-taking opportunities & density     │
│  - AudioQualityAssessor: SNR, background noise, low volume alerts      │
│  - Time-windowed telemetry timeline (5.0s discrete windows)            │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Subsystem Deep Dive

### 3.1. Audio Preprocessing & Quality Diagnostics (`preprocessing.py`, `quality.py`)

#### 1. Resampling & Channel Normalization
Incoming audio streams from classroom cameras or microphones can arrive at variable sample rates (e.g. 44.1 kHz, 48 kHz, 8 kHz). OBSERVOX normalizes all signals to standard **16,000 Hz** float32 mono using `scipy.signal.resample_poly` with GCD downsampling to minimize anti-aliasing phase distortion.

#### 2. Digital Clipping Detection
Microphones with excessive input gain truncate signal peaks, causing severe harmonic distortion:
$$\text{Clipping Ratio} = \frac{\sum [|x[n]| \ge 0.99]}{N}$$
If the clipping ratio exceeds $0.1\%$, the engine generates an actionable warning: *"Microphone gain is set too high. Reduce input sensitivity to prevent digital saturation."*

#### 3. Noise Floor & Signal-to-Noise Ratio (SNR) Estimation
Classrooms feature stationary background noise (HVAC fans, projectors, outdoor street traffic). The engine computes the **10th percentile** of short-time frame RMS energies as the ambient noise floor:
$$\text{Noise Floor} = \text{Percentile}_{10}(\text{RMS}_{\text{frames}})$$
$$\text{SNR}_{\text{dB}} = 20 \log_{10} \left( \frac{\text{Mean RMS}}{\text{Noise Floor}} \right)$$
If $\text{SNR} < 12\text{ dB}$, a warning advises the instructor of elevated background noise.

---

### 3.2. Multi-Feature Voice Activity Detection (`vad.py`)

#### Architectural Evaluation: Silero VAD vs. Multi-Feature Spectral VAD
- **Silero VAD Evaluation:** While Silero VAD provides state-of-the-art neural speech boundary detection, it mandates PyTorch (~800MB–2GB) or ONNX Runtime with native binary shared libraries. In local offline classroom environments, these heavy dependencies induce significant installation bloat and binary DLL compatibility issues.
- **Implemented Solution:** OBSERVOX implements a multi-feature signal processing VAD combining:
  1. **Sub-Band Speech Energy Concentration:** Human vocal tract formants concentrate between $300\text{ Hz}$ and $3,400\text{ Hz}$. The detector calculates the ratio of power spectral density in this band relative to total energy.
  2. **Adaptive Noise-Floor Thresholding:** Compares short-time frame energy against the dynamically tracked noise floor ($E > 2.2 \times \text{Noise Floor}$).
  3. **Voicing Zero-Crossing Bounds:** Vowels and voiced speech exhibit bounded ZCR ($0.02 \le \text{ZCR} \le 0.45$).
  4. **Hangover Smoothing:** Natural continuous speech contains unvoiced stop consonants (e.g. /p/, /t/, /k/) with 50–150ms energy dips. The hangover state machine bridges pauses $< 250\text{ ms}$, preventing artificial fragmentation.

---

### 3.3. Acoustic Feature Extraction (`features.py`)

1. **Root Mean Square (RMS) Energy:** Quantifies overall signal amplitude and loudness:
   $$\text{RMS} = \sqrt{\frac{1}{N} \sum_{n=1}^N x[n]^2}$$
2. **Zero-Crossing Rate (ZCR):** Measures frequency of sign changes, distinguishing voiced speech from unvoiced noise and silence:
   $$\text{ZCR} = \frac{1}{N-1} \sum_{n=1}^{N-1} \mathbb{I}(x[n] \cdot x[n-1] < 0)$$
3. **Spectral Centroid:** The center of gravity of the frequency spectrum:
   $$\text{Centroid} = \frac{\sum_k f_k |X[k]|}{\sum_k |X[k]|}$$
4. **Spectral Rolloff (85%):** Frequency below which $85\%$ of the total spectral power is contained, separating muffled low-rumble noise from speech.
5. **Acoustic Variability:** Standard deviation of short-time RMS energy across a window. Continuous drone noise has near-zero variability, while active discussion exhibits high dynamic variance.
6. **MFCCs (13 Bands):** Standard Mel-Frequency Cepstral Coefficients capturing broad acoustic timbre.

---

### 3.4. Discussion Dynamics & Turn-Taking Estimation (`discussion.py`)

Quantifies whether classroom acoustic activity reflects active student dialogue, continuous instructor lecture, or quiet study:
- **Speech Segments:** Extracted intervals $[t_{\text{start}}, t_{\text{end}}]$ with mean speech confidence.
- **Turn-Taking Opportunities:** Consecutive speech bursts separated by brief conversational pauses ($0.3\text{s} \le \Delta t \le 2.5\text{s}$). Frequent turn opportunities signify active dialogue between speakers.
- **Discussion Density Score (0–100):** Synthesizes turn-taking rate and speech duration balance into a single metric for pedagogical monitoring.
- **Acoustic Trend Classification:**
  - `interactive_discussion`: High speech ratio ($>30\%$) with $\ge 1$ conversational turns.
  - `teacher_monologue`: High continuous speech ratio ($>70\%$) with zero conversational turns.
  - `quiet_study`: Speech ratio $< 10\%$.
  - `ambient_lecture`: Moderate speech ratio ($30\% - 70\%$).

