# OBSERVOX Comprehensive System Architecture & Engineering Specifications

This document outlines the end-to-end system architecture, processing pipelines, multimodal fusion algorithms, and relational database schema for **OBSERVOX**.

---

## 1. High-Level System Architecture

OBSERVOX decouples client presentation from domain processing and persistence. The system operates locally on edge hardware with zero cloud transmission:

```mermaid
flowchart TD
    subgraph Client & Presentation Tier
        UI["Streamlit Observation Dashboard<br/>app.py (Port 8501)"]
        CLI["Developer & Benchmark CLI<br/>scripts/run_all_benchmarks.py"]
        API_Client["External Clients / LMS Integration<br/>(FastAPI Consumers)"]
    end

    subgraph Service Orchestration Tier
        SS["SessionService<br/>(Lifecycle & Session Clock)"]
        PS["ProcessingService<br/>(Pipeline Coordinator)"]
        ES["ExportService<br/>(CSV / JSON Engine)"]
    end

    subgraph Multimodal Perception Tier
        subgraph Vision Pipeline
            CAM["Video Source<br/>(Webcam / MP4 / Synthetic)"] --> FD["MediaPipe Face Detector<br/>(BlazeFace Short-Range)"]
            FD --> AFT["Anonymous Face Tracker<br/>(IoU Spatial Re-association)"]
            AFT --> PA["Presence Attendance Engine<br/>(Temporal Intervals)"]
        end

        subgraph Audio Pipeline
            MIC["Acoustic Input<br/>(Microphone / WAV)"] --> AP["Audio Preprocessor<br/>(Bandpass 80Hz-8kHz)"]
            AP --> VAD["Voice Activity Detector<br/>(Energy + Spectral Flux)"]
            VAD --> AA["Audio Feature Analyzer<br/>(RMS, ZCR, SNR Proxy)"]
        end
    end

    subgraph Feature Fusion & Intelligence Tier
        SYNC["Multimodal Synchronizer<br/>(Time-Binning Clock Align)"]
        FUS["Multimodal Fusion Engine<br/>(Weighted Observable Proxy)"]
        RE["Adaptive Recommendation Engine<br/>(Context-Aware Heuristics)"]
        ML["ML Subsystem & MLOps<br/>(Random Forest / Gradient Boosting)"]
    end

    subgraph Persistence & Storage Tier
        DB_FAC["DatabaseManager Facade"]
        SQLITE[("SQLite Database<br/>WAL Mode (observox.db)")]
        MIGR["Migration Runner<br/>(schema_migrations)"]
        REG[("Model Registry<br/>(models/mlops)")]
    end

    UI --> SS & PS & ES & DB_FAC
    CLI --> PS & ML
    API_Client --> PS & DB_FAC
    
    PS --> Vision Pipeline
    PS --> Audio Pipeline
    Vision Pipeline & Audio Pipeline --> SYNC
    SYNC --> FUS
    FUS --> RE & ML
    
    SS & PS & ES & RE & ML --> DB_FAC
    DB_FAC --> SQLITE
    MIGR --> SQLITE
    ML --> REG
```

---

## 2. Synchronized Processing Pipeline

The multimodal pipeline aligns continuous asynchronous media streams into discrete analysis windows:

```mermaid
sequenceDiagram
    autonumber
    participant V as Video Source (15 FPS)
    participant A as Audio Stream (16 kHz PCM)
    participant S as Multimodal Synchronizer
    participant F as Fusion Engine
    participant M as ML Inference Engine
    participant D as DatabaseManager

    Note over V,A: Continuous In-Memory Perception
    V->>S: Push Video Detection Frame (bbox, confidence, t_v)
    A->>S: Push Audio Signal Window (rms, zcr, vad_ratio, t_a)
    
    Note over S: Discrete Window Binning (e.g. 5.0s window)
    S->>S: Clock Alignment & Time Binning
    S->>S: Handle Missing Modalities (Zero-Padding / Flags)
    
    S->>F: Dispatch SynchronizedWindow
    F->>F: Compute Visual Presence Ratio (Coverage %)
    F->>F: Compute Acoustic Activity Ratio (Speech %)
    F->>F: Compute Physical Motion (Spatial Displacement)
    F->>F: Calculate Observable Activity Proxy (0-100)
    
    F->>M: Forward Feature Vector (10 Dimensions)
    M->>M: Predict Classroom Pattern (Lecture / Discussion / Group)
    M->>M: Detect Anomaly (Isolation Forest Outlier Score)
    
    F->>D: Persist WindowActivityScore
    M->>D: Persist Model Predictions & Anomaly Flag
```

---

## 3. Multimodal Signal Fusion Architecture

The fusion architecture combines normalized unimodal signals into an explainable 0–100 physical activity proxy:

```mermaid
flowchart LR
    subgraph Inputs
        V_IN["Visual Detections<br/>(Face Tracks, Bounding Boxes)"]
        A_IN["Acoustic Samples<br/>(Raw Audio Buffer)"]
    end

    subgraph Feature Extraction
        FE_V["Visual Features:<br/>• Presence Ratio (P_vis)<br/>• Movement Distance (M_disp)<br/>• Detection Confidence (C_det)"]
        FE_A["Acoustic Features:<br/>• RMS Energy (E_rms)<br/>• Speech Ratio (R_vad)<br/>• Noise Floor (N_floor)"]
    end

    subgraph Window Synchronization
        WIN["Synchronized Window (Δt = 5.0s)<br/>Session Clock Timestamp Alignment"]
    end

    subgraph Fused Observable Score
        CALC["Explainable Linear Fusion Formula:<br/>Score = 100 × (w_v · P_vis + w_a · R_vad + w_m · M_disp)<br/>where w_v + w_a + w_m = 1.0"]
        ZONE["Activity Zone Classification:<br/>• Low Activity: 0 – 29<br/>• Moderate Activity: 30 – 69<br/>• High Activity: 70 – 100"]
    end

    subgraph Downstream Consumers
        REC["Pedagogical Recommendation Engine"]
        REP["Session Reports & CSV Exports"]
        UI_DISP["Real-Time Dashboard Chart"]
    end

    V_IN --> FE_V
    A_IN --> FE_A
    FE_V & FE_A --> WIN
    WIN --> CALC
    CALC --> ZONE
    ZONE --> REC & REP & UI_DISP
```

---

## 4. Relational Database Entity-Relationship Diagram

OBSERVOX utilizes SQLite (with WAL journaling and foreign key constraints enabled) abstracting persistence through the Repository pattern:

```mermaid
erDiagram
    SESSIONS ||--o{ PARTICIPANTS : contains
    SESSIONS ||--o{ ATTENDANCE : records
    SESSIONS ||--o{ TRACKING_EVENTS : logs
    SESSIONS ||--o{ AUDIO_METRICS : captures
    SESSIONS ||--o{ FUSION_SCORES : calculates
    SESSIONS ||--o{ RECOMMENDATIONS : triggers
    RECOMMENDATIONS ||--o{ FEEDBACK : receives
    SESSIONS ||--o{ AUDIT_LOGS : audits

    SESSIONS {
        text id PK "UUID / Slug"
        text title "Lecture Title"
        text status "active | paused | completed"
        text start_time "ISO-8601 UTC"
        text end_time "ISO-8601 UTC"
        real duration_seconds "Total elapsed"
        text created_at "ISO-8601 UTC"
    }

    PARTICIPANTS {
        text id PK "UUID"
        text session_id FK
        integer track_id "Anonymous Ephemeral ID"
        text student_name "Instructor-Mapped Name"
        text student_id "Institutional Student ID"
        text notes "Audit notes"
    }

    ATTENDANCE {
        text id PK "UUID"
        text session_id FK
        integer track_id "Ephemeral ID"
        text roster_name "Mapped Name"
        text student_id "Student ID"
        text status "present | insufficient_presence | pending"
        real presence_duration_seconds "Presence sum"
        real presence_percentage "Ratio %"
        integer detection_intervals "Count"
        real first_seen "Seconds offset"
        real last_seen "Seconds offset"
    }

    TRACKING_EVENTS {
        integer id PK "Autoincrement"
        text session_id FK
        integer track_id "Ephemeral Track ID"
        real timestamp "Session offset (s)"
        real bbox_x "Normalized x"
        real bbox_y "Normalized y"
        real bbox_w "Normalized width"
        real bbox_h "Normalized height"
        real confidence "Detection confidence"
        text status "active | occluded"
    }

    AUDIO_METRICS {
        integer id PK "Autoincrement"
        text session_id FK
        real window_start "Seconds offset"
        real window_end "Seconds offset"
        real rms_energy "Amplitude RMS"
        real zero_crossing_rate "ZCR"
        real noise_level "Ambient dB proxy"
        real vad_confidence "Speech ratio"
    }

    FUSION_SCORES {
        integer id PK "Autoincrement"
        text session_id FK
        real window_start "Seconds offset"
        real window_end "Seconds offset"
        real visual_presence "0.0 - 1.0"
        real audio_activity "0.0 - 1.0"
        real movement_level "0.0 - 1.0"
        real activity_score "0.0 - 100.0"
        real confidence "Fusion confidence"
        text label "Classroom Pattern"
    }

    RECOMMENDATIONS {
        text id PK "UUID"
        text session_id FK
        real timestamp "Seconds offset"
        text condition "Triggered heuristic"
        text explanation "Observed evidence"
        text suggestion "Pedagogical action"
        text rule_source "Rule Identifier"
        text priority "Urgent | Warning | Medium | Info"
        text confidence "Low | Medium | High"
        text supporting_metrics "JSON Payload"
    }

    FEEDBACK {
        integer id PK "Autoincrement"
        text session_id FK
        text recommendation_id FK
        text user_id "Instructor identifier"
        text action "accepted | rejected"
        integer rating "1 to 5"
        text comment "Instructor notes"
        text created_at "ISO-8601 UTC"
    }

    AUDIT_LOGS {
        integer id PK "Autoincrement"
        text event_type "SESSION_START | ROSTER_MAP | PURGE"
        text entity_id "Target ID"
        text payload "Structured JSON payload"
        text timestamp "ISO-8601 UTC"
    }
```

---

## 5. Security & Isolation Boundary

1. **Hardware Ingestion Isolation:** Video frame pointers are processed in-memory and deallocated by garbage collection after face tracking is completed. Video buffers are never committed to disk.
2. **Database Concurrency:** SQLite is initialized with `PRAGMA journal_mode=WAL;` and `PRAGMA busy_timeout=5000;`, enabling concurrent read queries without blocking write transactions.
3. **Repository Pattern:** Domain repositories isolate raw SQL execution behind typed interfaces with parameterized inputs, eliminating SQL injection vectors.

