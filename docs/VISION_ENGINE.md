# OBSERVOX — Advanced Computer Vision Engine Documentation

**Subsystem:** Vision, Anonymous Face Tracking & Presence Attendance  
**Status:** Implemented & Verified (Phase 2 Upgrade)  
**Version:** 2.0.0  
**Engineers:** Senior Computer Vision & Real-Time Video Processing Engineers  
**Date:** November 2026  

---

## 1. Overview and Core Philosophy

The OBSERVOX Vision Engine provides real-time, privacy-preserving face detection, anonymous spatial tracking, and sustained presence estimation for classroom environments.

### Guiding Principles:
1. **Zero Biometric Recognition:** The engine never extracts facial landmark embeddings, deep neural feature vectors, or biometric templates. Students are identified strictly through transient, localized bounding boxes and temporary integer tracks (`#1`, `#2`, ...).
2. **Ephemeral Frame Lifecycle:** Video frames captured from local USB webcams or video files are analyzed in memory and immediately discarded. No video files, raw images, or facial crops are written to disk or transmitted across networks.
3. **Robustness to Classroom Realities:** Lecture halls exhibit adverse lighting (dim overhead projectors, window glare, backlighting), head turns, brief occlusions, and variable camera distances. The engine is engineered to handle these conditions gracefully.
4. **Local-First & Real-Time Performance:** Operates at 35–50+ FPS on standard CPU hardware without dedicated GPU acceleration.

---

## 2. Architecture & Subsystem Components

```
┌────────────────────────────────────────────────────────────────────────┐
│                        Video Source (capture.py)                       │
│  - Camera resolution & FPS negotiation                                  │
│  - DirectShow (Win) / V4L2 (Linux) backend abstraction                 │
│  - Adaptive frame skipping for low-tier hardware                        │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ BGR Frame
┌───────────────────────────────────▼────────────────────────────────────┐
│                  Photometric & Quality Diagnostics                     │
│  - Laplacian variance blur detection (confidence.py)                   │
│  - Detailed luminance, contrast & exposure evaluation                  │
│  - CLAHE contrast enhancement in LAB space (adaptive on/off)           │
│  - Camera positioning & angle guidance (calibration.py)                │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ Preprocessed RGB Frame
┌───────────────────────────────────▼────────────────────────────────────┐
│                    MediaPipe Face Detector (Tasks API)                 │
│  - BlazeFace short-range float16 local TFLite/Task model               │
│  - Multi-scale bounding box extraction & confidence scoring            │
│  - Partitioned detections: D_high (>= 0.45) & D_low (0.15 - 0.45)      │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ RawDetections
┌───────────────────────────────────▼────────────────────────────────────┐
│               Advanced ByteTrack Anonymous Tracker (tracker.py)        │
│  - Constant-velocity motion prediction (vx, vy, vw, vh)                │
│  - Stage 1: High-confidence IoU association (D_high <-> Tracked/Lost)  │
│  - Stage 2: Low-confidence association (D_low <-> Unmatched Tracks)    │
│  - Stage 3: Duplicate track suppression (IoU > 0.65 NMS)               │
│  - Stage 4: Tentative track initialization & inactive pruning          │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ TrackingFrameResult
┌───────────────────────────────────▼────────────────────────────────────┐
│                 Temporal Presence & Analytics Engines                  │
│  - Interval merging with gap tolerance (presence.py)                   │
│  - 4-Tier attendance classification (Present / Insufficient / Pending) │
│  - Aggregate 2D spatial movement heatmap (analytics.py)                │
│  - Tracking stability & ID switch metrics                              │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Subsystem Deep Dive

### 3.1. Photometric Calibration & Quality Assessment (`calibration.py`, `confidence.py`)

#### 1. Laplacian Variance Blur Detection
Measures focus and optical sharpness via discrete 2D convolution with the Laplacian operator:
$$\text{Score} = \text{Var}(\nabla^2 I)$$
- **Score $\ge 60.0$:** Frame is sharp and focused.
- **Score $< 60.0$:** Frame is flagged as blurred (e.g. dirty lens, focus drift, rapid motion).

#### 2. Comprehensive Exposure & Contrast Analysis
Evaluates the grayscale luminance histogram across three parameters:
- **Mean Luminance ($\mu$):** Underexposed if $\mu < 40.0$, Overexposed if $\mu > 215.0$.
- **Dynamic Contrast ($\sigma$):** Standard deviation of luminance. Flagged as low contrast if $\sigma < 18.0$.
- **Highlight / Shadow Clipping:** Pixels with $I < 20$ (underexposed ratio) and $I > 240$ (overexposed ratio). Detects backlight conditions when both dark foreground and blown-out background co-occur.

#### 3. Adaptive CLAHE Enhancement
When poor lighting or backlighting is detected, the frame is converted to the **CIE LAB** color space. Contrast Limited Adaptive Histogram Equalization (CLAHE) is applied exclusively to the **L (Luminance)** channel with `clipLimit=2.0` and `tileGridSize=(8, 8)`:
$$L_{\text{enhanced}} = \text{CLAHE}(L), \quad I_{\text{BGR}} = \text{LAB2BGR}(L_{\text{enhanced}}, A, B)$$
This boosts detection recall in dark lecture halls without altering color tones or inducing chromatic artifacts.

---

### 3.2. Advanced ByteTrack-Style Anonymous Tracker (`tracker.py`)

Standard IoU trackers discard low-confidence detections ($S < 0.50$). However, in classroom settings, students frequently turn their heads, look down at notebooks, or experience partial hand/laptop occlusion, dropping detection confidence into the $0.15 \le S < 0.50$ range. Discarding these detections causes track fragmentation, losing the student's ID and creating spurious new IDs upon reappearance.

OBSERVOX implements the **ByteTrack** two-stage association paradigm:

#### 1. Constant Velocity Motion Prediction
Each track maintains a spatial center $(c_x, c_y)$, dimensions $(w, h)$, and estimated velocities $(v_x, v_y, v_w, v_h)$ updated via an exponential moving average ($\alpha = 0.60$):
$$v_{x, t} = 0.60(c_{x, t} - c_{x, t-1}) + 0.40 v_{x, t-1}$$
During missing detection frames, the track predicts its anticipated bounding box:
$$\hat{c}_x = c_x + v_x, \quad \hat{c}_y = c_y + v_y$$

#### 2. Two-Stage Bipartite Association
- **Stage 1 (Primary Matching):** Matches high-confidence detections ($S \ge 0.45$) with active and lost tracks using IoU matching ($T_{\text{IoU}} = 0.30$).
- **Stage 2 (Occlusion Recovery):** Matches remaining unmatched tracks with low-confidence detections ($0.15 \le S < 0.45$). This recovers occluded or turned faces before the track is dropped.
- **Stage 3 (Track State Updating):** Unmatched tracks enter `LOST` state. While lost, their spatial box is extrapolated with velocity, and confidence decays by 5% per frame. If inactive for longer than `max_inactive_frames` (default: 15 frames) or `max_disappearance_seconds` (default: 2.0s), the track is marked `REMOVED`.
- **Stage 4 (New Track Initialization & Duplicate Suppression):** Remaining unmatched high-confidence detections initialize new tracks. If a new detection overlaps an existing active track with $\text{IoU} > 0.65$, duplicate suppression prevents redundant ID creation.

---

### 3.3. Presence Estimation Engine (`presence.py`)

The attendance engine translates discrete tracking timestamps into sustained presence intervals.

#### 1. Temporal Interval Merging
Individual frame detections are not counted as isolated attendance points. Consecutive detections separated by a gap $\le \text{max\_disappearance\_seconds}$ (default: 30.0s) are bridged into contiguous `PresenceInterval` segments:
$$\text{If } (t_{k} - t_{k-1}) \le \Delta t_{\text{max}}, \quad \text{Interval}_{\text{end}} = t_k$$
Isolated single-frame detections are credited with a configurable minimum quantum (default: 1.0s).

#### 2. 4-Tier Attendance Classification
- **`Present`:** $\text{Presence \%} \ge \text{min\_presence\_percentage}$ (75%) **AND** $\text{Duration} \ge \text{min\_duration}$ (300s).
- **`Pending Confirmation`:** Borderline presence within `borderline_tolerance_percentage` (10%) of the threshold or session currently in-progress.
- **`Insufficient Presence`:** Presence below borderline threshold.
- **`Not Detected`:** Zero detected intervals.

---

### 3.4. Visual Analytics & Diagnostic Metrics (`analytics.py`)

#### 1. Aggregate Movement Heatmap
Maintains an anonymous $32 \times 24$ spatial grid over the camera view. When active participant bounding boxes are detected, spatial occupancy is accumulated with a 2D Gaussian kernel:
$$\text{Grid}(x, y) \leftarrow \text{Grid}(x, y) + w_i$$
The grid is normalized to $[0.0, 1.0]$ and exported for dashboard visualization. It captures classroom seating distribution and movement hot-spots without storing student identities.

#### 2. Tracking Reliability Metrics
- **ID Switches:** Detected when an existing track is lost and a new track appears in the identical spatial vicinity within 1.0 second.
- **Occlusions Recovered:** Count of tracks that entered `temporary_lost` and were successfully recovered via Stage 2 ByteTrack matching.
- **Track Fragmentation:** Ratio of created tracks to true participants.

