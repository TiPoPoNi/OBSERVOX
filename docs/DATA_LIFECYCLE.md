# DATA LIFECYCLE & RETENTION SPECIFICATION (PHASE 9)

## 1. Overview & Data Philosophy

OBSERVOX operates under the core privacy engineering tenet of **Data Minimization and Ephemeral Processing**. 

In an educational observation setting, students and educators possess fundamental rights regarding their digital privacy and biometric sovereignty. OBSERVOX treats high-bandwidth raw sensor data (video frames, raw audio recordings) as transient signals whose sole purpose is extracting high-level pedagogical analytics. Raw media is discarded immediately after analysis, leaving only anonymous numerical metrics and aggregated attendance counts.

```mermaid
flowchart TD
    subgraph 1. Ingestion & Validation
        RAW[Raw Sensor Feed / File Upload] --> VAL["Input Sanitizer & Byte Validator"]
        VAL --> TMP["Ephemeral SafeTemporaryFile (Disk / RAM)"]
    end

    subgraph 2. In-Memory Extraction
        TMP --> V_DEC["Vision: Face Detection (Bounding Box)"]
        TMP --> A_DEC["Audio: VAD & Acoustic Extraction (RMS/ZCR)"]
        V_DEC --> TRK["IoU / ByteTrack (track_id: Integer)"]
        A_DEC --> VAD["Speech Segments (start, end, confidence)"]
    end

    subgraph 3. Immediate Media Purge
        TMP -.->|"Task Completion / Exception"| PURGE["Unlink Temporary Media (0 B on Disk)"]
    end

    subgraph 4. Feature Fusion & Aggregation
        TRK --> FUS["Multimodal Synchronizer (Window Activity Score)"]
        VAD --> FUS
        FUS --> AGG["Aggregate Metrics (Attendance % & Class Energy)"]
    end

    subgraph 5. Relational Persistence
        AGG --> DB[("SQLite Database (Foreign Keys ON)")]
        DB --> EXP["Export Service (Sanitized CSV / JSON)"]
    end

    subgraph 6. End-of-Life & Deletion
        DB --> RET{"Retention Window (Default: 90 Days)"}
        RET -->|Expired| RET_DEL["Automated Cascading Purge"]
        DB -->|Right to Erasure| REQ_DEL["Hard Deletion (DELETE /api/v1/sessions/:id)"]
    end
```

---

## 2. Step-by-Step Data Flow Stages

### Stage 1: Ingestion & Validation
- **Source:** Direct camera/mic hardware capture (`sounddevice`, `cv2.VideoCapture`) or user-uploaded file (`.mp4`, `.wav`, `.csv`).
- **Validation:**
  - Filename sanitized via `sanitize_filename()` to eliminate path traversal characters.
  - Payload size strictly bounded: $\le 500$ MB for video, $\le 100$ MB for audio, $\le 10$ MB for CSV.
  - Magic byte signatures verified to reject disguised binaries.
- **Storage:** Stored in a cryptographically unpredictable temporary file (`SafeTemporaryFile`) in a restricted OS temporary directory.

### Stage 2: Ephemeral In-Memory Extraction
- **Vision Pipeline:**
  - MediaPipe extracts face bounding boxes `[x, y, w, h]` and confidence scores per frame.
  - **Zero Facial Embeddings:** Landmark coordinates are converted strictly into spatial bounding boxes. No 128D, 256D, or 512D facial embedding vectors are generated or cached.
  - Spatial tracker associates detections across consecutive frames via IoU matching, assigning an ephemeral integer `track_id` (e.g. `P1`, `P2`).
- **Audio Pipeline:**
  - Audio waveform is processed in sliding frames (20–30 ms) to compute RMS energy, Zero-Crossing Rate, and spectral centroid.
  - Voice Activity Detection (VAD) produces non-reconstructible binary segments `(start_time, end_time, confidence)`.
  - Raw audio buffers in RAM are freed once frame features are derived.

### Stage 3: Immediate Media Purge
- Under default configuration (`DELETE_RAW_MEDIA_AFTER_PROCESSING = True`), uploaded media files are immediately unlinked from the filesystem once feature extraction finishes.
- In-memory NumPy arrays representing raw video frames and audio waveforms are dereferenced for Python garbage collection.
- Temporary files created by `SafeTemporaryFile` are unlinked inside a `finally:` block, guaranteeing cleanup even during unhandled pipeline exceptions.

### Stage 4: Multimodal Fusion & Feature Aggregation
- Temporal feature synchronizer aligns visual presence durations with acoustic speech windows over analysis windows (e.g. 5-second intervals).
- Produces abstract pedagogical metrics:
  - Aggregate visual presence ratio $[0.0, 1.0]$.
  - Speech activity ratio $[0.0, 1.0]$.
  - Multimodal engagement index $[0.0, 100.0]$.
- **Zero Raw Signals Transferred:** No audio recordings or video frames enter the recommendation agent or analytics engine.

### Stage 5: Relational Persistence
Persistent data stored in SQLite / PostgreSQL contains strictly non-biometric structured records:
- **`sessions`:** Session ID, title, course, instructor, timestamps, duration, configuration parameters.
- **`attendance_records`:** Ephemeral participant label (e.g. `Student_1`), first seen, last seen, duration present, attendance status (`Present`, `Late`, `Absent`).
- **`tracking_observations`:** Normalized bounding box coordinates `[x, y, w, h]`, confidence, and timestamp.
- **`audio_metrics` / `fusion_metrics`:** Numerical RMS, ZCR, speech ratio, and engagement score per time window.
- **`recommendations` & `instructor_feedback`:** Pedagogical insights, severity flags, and instructor action records.
- **`audit_events`:** User ID, action type, resource ID, and timestamp.

---

## 3. Data Retention & Right to Erasure

### 3.1 Automated Data Retention Windows
Institutional policies frequently dictate maximum retention intervals for student attendance and session records.
- Configurable retention parameter: `DATA_RETENTION_DAYS` (default: 90 days).
- Automated scheduled cleanup via `SessionRepository.purge_expired_sessions(retention_days)` or `DatabaseManager.purge_expired_sessions()`.
- Expired sessions and all associated foreign-key records are permanently deleted.

### 3.2 Right to Erasure ("Right to Be Forgotten")
In accordance with GDPR Article 17 and FERPA guidelines, institutions can execute hard data deletion requests:

1. **REST API Endpoint:**
   ```http
   DELETE /api/v1/sessions/{session_id}
   Authorization: Bearer <ADMIN_OR_INSTRUCTOR_TOKEN>
   ```
2. **Database Engine Execution:**
   - Initiates an atomic transaction.
   - Executes cascading deletion across:
     - `tracking_observations`
     - `audio_metrics`
     - `fusion_metrics`
     - `feature_windows`
     - `instructor_feedback`
     - `recommendations`
     - `attendance_records`
     - `sessions`
   - Unlinks all exported CSV, JSON, and PDF summary artifacts associated with the session.
   - Logs an audit event in `audit_events` recording the deletion action and user identity.

---

## 4. Privacy & Data Lifecycle Guarantees

| Dimension | Policy Specification | Technical Implementation |
|---|---|---|
| **Raw Video Persistence** | 0% persistent storage | Discarded immediately after inference via `SafeTemporaryFile` |
| **Raw Audio Persistence** | 0% persistent storage | Audio buffers unlinked immediately after VAD / feature extraction |
| **Facial Biometrics** | 0% facial recognition vectors | MediaPipe coordinates converted solely to spatial bounding box `[x, y, w, h]` |
| **Voiceprints** | 0% acoustic speaker embeddings | VAD extracts binary speech intervals without acoustic speaker identification |
| **Cloud Telemetry** | 0 external telemetry | Processing runs entirely on-premise; zero analytics sent to external clouds |
| **Data Retention** | Configurable (Default 90 days) | Automated cutoff purge via `purge_expired_sessions()` |
| **Data Portability** | Full tabular export | Instructor can export complete session metrics to standard CSV or JSON |

