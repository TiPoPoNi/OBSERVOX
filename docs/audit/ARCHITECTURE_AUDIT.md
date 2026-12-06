# Architecture Audit: OBSERVOX

**Project:** Multimodal Attendance & Engagement Agent  
**Auditor:** Senior Software Architect  
**Date:** November 2026  
**Document:** `docs/audit/ARCHITECTURE_AUDIT.md`

---

## 1. System Overview & End-to-End Architecture

OBSERVOX is engineered as a local-first, privacy-preserving desktop and web analytics platform. The application is designed to intake classroom video feeds and acoustic audio, process them locally through two parallel perceptual pipelines, synchronize them into aligned temporal windows, score classroom activity, and generate rule-based pedagogical advice.

### Current High-Level Architecture Diagram

```mermaid
flowchart TD
    subgraph Ingestion["Input Ingestion Layer"]
        V_IN["Video Source<br/>(Webcam / MP4 / Simulation)"]
        A_IN["Audio Source<br/>(Mic / Video Extract / WAV)"]
    end

    subgraph VisionPipeline["Vision Subsystem (Anonymous)"]
        DET["MediaPipe FaceDetector<br/>(blaze_face_short_range.task)"]
        TRK["AnonymousFaceTracker<br/>(Greedy IoU Matching)"]
        ATT["PresenceAttendanceEngine<br/>(Interval Binning & Deductions)"]
        V_IN --> DET --> TRK --> ATT
    end

    subgraph AudioPipeline["Audio Subsystem (Acoustic)"]
        CONV["AudioSourceLoader<br/>(Mono 16kHz float32)"]
        ANZ["AudioAnalyzer<br/>(Windowed RMS & ZCR)"]
        A_IN --> CONV --> ANZ
    end

    subgraph StorageLayer["Persistence Layer (SQLite)"]
        DB[("attendance.db<br/>(7 Normalized Tables)")]
    end

    subgraph FusionEngine["Multimodal Fusion & Decision Support"]
        SYNC["MultimodalSynchronizer<br/>(Discrete 5.0s Windows)"]
        FUS["MultimodalFusionEngine<br/>(Explainable 0-100 Score)"]
        REC["TeachingRecommendationEngine<br/>(Deterministic Rules & Cooldown)"]
        
        TRK -.->|Tracking Events| SYNC
        ANZ -.->|Audio Metrics| SYNC
        SYNC --> FUS --> REC
    end

    subgraph PresentationLayer["Streamlit Presentation Layer (app.py)"]
        UI_TAB1["1. Dashboard Overview"]
        UI_TAB2["2. Live / Recorded Session"]
        UI_TAB3["3. Attendance Ledger"]
        UI_TAB4["4. Engagement Analytics"]
        UI_TAB5["5. Teaching Suggestions"]
        UI_TAB6["6. Session Reports"]
        UI_TAB7["7. Settings"]
    end

    ATT --> DB
    REC --> DB
    FUS --> DB
    ANZ --> DB
    DB --> PresentationLayer
```

---

## 2. Component Subsystem Deep-Dive

### 2.1 Computer Vision & Anonymous Face Tracking Pipeline

The vision pipeline is implemented across four modules in `src/attendance_agent/vision/`:

1. **`detector.py` (`FaceDetectorWrapper`):**
   - **Underlying Technology:** Google MediaPipe Tasks API (`vision.FaceDetector`) running `blaze_face_short_range.task`.
   - **Inference Mode:** Static image mode (`detect()`), processing BGR frames converted to RGB `mp.Image`.
   - **Biometric Compliance:** Generates only bounding boxes (`origin_x`, `origin_y`, `width`, `height`) and confidence scores. No facial landmarks, 3D mesh points, or identity feature embeddings are computed.
   - **Lighting Heuristic:** Evaluates mean grayscale pixel luminance. When mean luminance drops below 35.0, flags `low_light=True` to signal potential detector degradation.

2. **`tracker.py` (`AnonymousFaceTracker`):**
   - **Matching Algorithm:** Greedy spatial association using Intersection-over-Union (IoU). Computes an $M \times N$ IoU matrix between existing active tracks and new raw detections. Pairs with $\text{IoU} \ge 0.30$ (configurable) are associated in descending order of overlap.
   - **Track State Machine:**
     - `active`: Face detected in the current frame.
     - `temporary_lost`: Detection missing for $\le 15$ frames and $\le 2.0$ seconds. Track is retained to handle momentary head turns or brief occlusions.
     - `inactive`: Inactivity exceeds threshold.
     - `purged`: Once inactive frames exceed $3 \times \text{max\_inactive\_frames}$ (45 frames), the track object is deleted from memory.
   - **Motion Calculation:** Computes Euclidean centroid displacement between consecutive frame detections:
     $$\Delta d = \sqrt{(c_{x,t} - c_{x,t-1})^2 + (c_{y,t} - c_{y,t-1})^2}$$
     Accumulates `movement_distance` and stores a 60-frame sliding centroid trajectory history.

3. **`attendance.py` (`PresenceAttendanceEngine`):**
   - **Temporal Interval Binning:** Detection timestamps for each track ID are sorted and aggregated into contiguous presence intervals. If the time gap between consecutive detections is $\le 30.0\text{s}$ (`max_disappearance_seconds`), detections are merged into a single interval. Gaps exceeding 30 seconds split the presence intervals, automatically deducting student absence from the cumulative duration.
   - **Classification Rules:**
     - `Present`: Presence duration $\ge 300\text{s}$ AND Presence percentage $\ge 75\%$.
     - `Insufficient Presence`: Failed both criteria.
     - `Pending Confirmation`: Session is actively underway OR attendance is borderline (within 10% tolerance, e.g. 65%–74.9%).
     - `Not Detected`: Track duration is zero.

---

### 2.2 Audio Processing & Acoustic Analysis Pipeline

The acoustic pipeline in `src/attendance_agent/audio/` analyzes ambient sound patterns:

1. **`capture.py` (`AudioSourceLoader`, `MicrophoneCapture`):**
   - **Video Audio Demuxing:** Calls external `ffmpeg` binary via `subprocess` to extract audio from video containers (`.mp4`, `.avi`, `.mov`) into 16-bit PCM WAV.
   - **Standardization:** All signals are converted to 1D mono `float32` arrays resampled to $16,000\text{ Hz}$ via `soundfile` with `librosa.resample` fallback.
   - **Microphone Support:** Uses `sounddevice` with graceful module-level exception guards (`HAS_SOUNDDEVICE`) preventing crashes when PortAudio is absent.

2. **`analyzer.py` (`AudioAnalyzer`):**
   - **Root Mean Square (RMS) Energy:** Quantifies signal amplitude:
     $$\text{RMS} = \sqrt{\frac{1}{N}\sum_{i=1}^N s[i]^2}$$
   - **Zero-Crossing Rate (ZCR):** Quantifies frequency variation and spectral content:
     $$\text{ZCR} = \frac{1}{N-1}\sum_{i=1}^{N-1} \mathbb{I}(s[i] \cdot s[i-1] < 0)$$
   - **Acoustic Activity Decision:** Flags `activity_detected = True` if $\text{RMS} \ge 0.015$ AND $\text{ZCR} \ge 0.040$.
   - **Noise Level Categorization:** Low ($\text{RMS} < 0.015$), Moderate ($0.015 \le \text{RMS} < 0.120$), High ($\text{RMS} \ge 0.120$).
   - **Privacy Boundary:** Does **not** perform Automatic Speech Recognition (ASR), voiceprint enrollment, pitch estimation, or student speaker diarization.

---

### 2.3 Multimodal Synchronization & Fusion Pipeline

Implemented in `src/attendance_agent/fusion/`:

1. **`synchronizer.py` (`MultimodalSynchronizer`):**
   - Bins asynchronous visual tracking events and audio metrics into uniform, contiguous time windows (default $\Delta t = 5.0\text{s}$).
   - **Visual Features per Window:**
     - `visual_presence_ratio`: Fraction of frames in the window with at least 1 detected face (clamped to $[0.0, 1.0]$).
     - `movement_level`: Total track movement normalized against a reference scale ($40\text{ px}$):
       $$\text{movement\_level} = \min\left(1.0, \frac{\sum \Delta d}{40.0}\right)$$
     - `mean_detection_confidence`: Average MediaPipe detection score across window frames.
   - **Audio Features per Window:**
     - Overlapping audio metric windows are averaged to compute `rms_energy`, `zero_crossing_rate`, `audio_activity_ratio`, and `silence_ratio`.

2. **`scoring.py` (`MultimodalFusionEngine`):**
   - **Scoring Formulation:** Computes an explainable 0–100 session activity proxy:
     $$\text{Score} = (W_v \cdot \bar{v} + W_a \cdot \bar{a} + W_m \cdot \bar{m}) \times 100$$
     where default weights are $W_v = 0.40$ (visual presence), $W_a = 0.40$ (acoustic activity), and $W_m = 0.20$ (physical motion).
   - **Dynamic Missing Modality Re-weighting:**
     - *Both modalities present:* Normalized weights $0.4 / 0.4 / 0.2$; confidence $\ge 0.80$.
     - *Vision-only (missing audio):* Re-weights to $W_v = 0.70, W_m = 0.30, W_a = 0.0$; confidence discounted to $\le 0.65$.
     - *Audio-only (missing video):* Re-weights to $W_a = 1.0, W_v = 0.0, W_m = 0.0$; confidence discounted to $0.55$.
     - *Neither modality:* Score = 0, Confidence = 0, Label = "Insufficient data".
   - **Explainability:** Decomposes the total score into constituent point contributions: `visual_contribution`, `audio_contribution`, and `movement_contribution`, which sum precisely to `activity_score`.

---

### 2.4 Pedagogical Recommendation Agent

Implemented in `src/attendance_agent/agent/recommendations.py`:

```mermaid
flowchart LR
    WIN["Synchronized Window Score"] --> RE["TeachingRecommendationEngine"]
    subgraph Rules["Deterministic Heuristic Rules"]
        R1["SustainedLowActivityRule<br/>(Activity < 30 for 3+ windows)"]
        R2["IncreasingNoiseRule<br/>(Audio Activity >= 75%)"]
        R3["ReducedVisualPresenceRule<br/>(Visual Presence < 50%)"]
        R4["HighInteractionPeriodRule<br/>(Audio >= 60% & Motion >= 40%)"]
        R5["MissingModalityRule<br/>(Confidence <= 0.60)"]
        R6["ProlongedSilenceRule<br/>(Audio <= 5% for 4+ windows)"]
    end
    RE --> Rules
    Rules --> CD{"Cooldown Check<br/>(30s Elapsed?)"}
    CD -->|Yes| PQ["Priority Queue<br/>(Urgent > Warning > Medium > Info)"]
    CD -->|No| DROP["Suppressed (Anti-Fatigue)"]
    PQ --> REC_OUT["Triggered Recommendations"]
```

#### Evaluation: Adaptive vs. Rule-Based
- **Audit Verification:** The recommendation engine is **strictly deterministic and rule-based**. It contains zero neural networks, zero probabilistic classifiers, zero reinforcement learning policies, and zero LLM calls.
- **Rule Design:**
  1. `SustainedLowActivityRule`: Triggers if last $N=3$ windows have activity $< 30$. Priority escalated from `Medium` to `Urgent` if low activity extends to $5+$ windows.
  2. `IncreasingNoiseRule`: Triggers if audio activity $\ge 75\%$. Priority: `Warning`.
  3. `ReducedVisualPresenceRule`: Triggers if active tracking drops below $50\%$. Priority: `Warning`.
  4. `HighInteractionPeriodRule`: Triggers on concurrent audio $\ge 60\%$ and motion $\ge 40\%$. Priority: `Info`.
  5. `MissingModalityRule`: Triggers when sensor confidence $\le 0.60$. Priority: `Warning`.
  6. `ProlongedSilenceRule`: Triggers when silence persists for 4+ windows while students are visually present. Priority: `Info`.
- **Anti-Fatigue Mechanism:** Enforces a per-rule cooldown period (default $30.0\text{s}$) preventing spamming identical recommendations to the teacher.

---

### 2.5 Storage Subsystem & SQLite Data Lifecycle

Implemented in `src/attendance_agent/storage/database.py`:

```mermaid
erDiagram
    sessions ||--o{ participants : "has"
    sessions ||--o{ attendance_records : "has"
    sessions ||--o{ tracking_events : "records"
    sessions ||--o{ audio_metrics : "records"
    sessions ||--o{ fusion_scores : "evaluates"
    sessions ||--o{ recommendations : "generates"
    participants ||--o| attendance_records : "maps to"

    sessions {
        string id PK
        string title
        string start_time
        string end_time
        float duration_seconds
        string status
        string created_at
        string updated_at
    }

    participants {
        int id PK
        string session_id FK
        int track_id
        string roster_name
        string student_id
        string notes
        string created_at
    }

    attendance_records {
        int id PK
        string session_id FK
        int participant_id FK
        int track_id
        string status
        float first_seen
        float last_seen
        float presence_duration_seconds
        float presence_percentage
        int detection_intervals
        string created_at
        string updated_at
    }

    tracking_events {
        int id PK
        string session_id FK
        int track_id
        float timestamp
        float bbox_x
        float bbox_y
        float bbox_w
        float bbox_h
        float confidence
        string status
    }

    audio_metrics {
        int id PK
        string session_id FK
        float timestamp
        float window_start
        float window_end
        float rms_energy
        float zero_crossing_rate
        int activity_detected
        string noise_level
    }

    fusion_scores {
        int id PK
        string session_id FK
        float window_start
        float window_end
        float visual_presence
        float audio_activity
        float movement_level
        float activity_score
        float confidence
        string label
    }

    recommendations {
        string id PK
        string session_id FK
        float timestamp
        string condition
        string explanation
        string suggestion
        string confidence
        string rule_source
        string priority
        string supporting_metrics
    }
```

- **Relational Integrity:** Foreign keys are explicitly enforced on every connection via `PRAGMA foreign_keys = ON;`. All child tables specify `ON DELETE CASCADE` referencing `sessions(id)`, ensuring complete, leak-free cascading deletion when a session is purged.
- **Indexing:** Dedicated B-tree indexes exist for fast filtering:
  - `idx_tracking_session_track` on `tracking_events(session_id, track_id)`
  - `idx_attendance_session` on `attendance_records(session_id)`
  - `idx_audio_session` on `audio_metrics(session_id)`
  - `idx_fusion_session` on `fusion_scores(session_id)`
  - `idx_recommendations_session` on `recommendations(session_id)`
- **Concurrency & WAL Mode:** The database currently uses default rollback journal mode. Under heavy write operations (batch tracking event insertion during video playback), WAL mode (`PRAGMA journal_mode=WAL;`) should be enabled to prevent database locking between reader threads and writer threads.

---

### 2.6 Streamlit UI State Management & Lifecycle

In `app.py`:
- **State Initialization:** Session state holds `tracker`, `detector`, `session_active`, `current_session_id`, `session_start_time`, and `live_track_events`.
- **Rerun Triggers:** `st.rerun()` is triggered upon session start, session finalize, roster mapping, and synthetic demo creation.
- **Critical Architectural Flaw:**
  The Streamlit execution model reruns the entire script from top to bottom on each interaction. In Section 2, the video processing loops (`while frame_idx < max_frames:`) run synchronously inside the Streamlit script execution thread, sleeping via `time.sleep()`. This blocks the thread, prevents UI responsive cancelling, and risks connection timeouts on Streamlit Community Cloud.

---

## 3. Architectural Gaps & Recommendations

### Gap 1: Disconnected Multimodal Execution in UI
- **Current State:** Section 2 processes video frames and updates `live_track_events`. Upon clicking "Finalize Session", only attendance records are written. No audio extraction or fusion is triggered.
- **Target Architecture:** Add an automated post-session ingestion or real-time dual-worker ingestion pipeline that extracts audio, computes acoustic windows, synchronizes timelines, evaluates fusion scores, and runs the recommendation rules before marking the session completed.

### Gap 2: Monolithic Single-File Layout
- **Current State:** `app.py` contains 1,086 lines encompassing database queries, UI presentation, canvas annotation, and video loops.
- **Target Architecture:** Decompose `app.py` into:
  - `src/attendance_agent/ui/app.py`: Minimal controller mounting tabs.
  - `src/attendance_agent/ui/components/`: Reusable charts and widgets.
  - `src/attendance_agent/ui/views/`: 7 modular view controllers corresponding to each tab.

### Gap 3: Cloud WebRTC vs. Local DirectShow Webcam
- **Current State:** `VideoSource` attempts `cv2.VideoCapture(int(cam_idx), cv2.CAP_DSHOW)` on the server. On Streamlit Cloud, no server camera device exists.
- **Target Architecture:** Provide browser-side video capture via `streamlit-webrtc` or `st.camera_input`, streaming frames to the backend detector.

