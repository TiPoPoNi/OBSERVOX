# PRIVACY BY DESIGN & DATA GOVERNANCE SPECIFICATION (PHASE 9)

## 1. Executive Summary & Epistemic Philosophy

OBSERVOX adheres strictly to **Privacy-by-Design** and **Data Minimization** principles under FERPA (Family Educational Rights and Privacy Act) and GDPR (General Data Protection Regulation). The platform functions as an observational decision-support tool for educators while preventing surveillance overreach.

```mermaid
flowchart TD
    subgraph Data Capture & Consent Tier
        Cam["Classroom Camera / Mic"] --> CCheck{"Explicit Instructor<br/>Consent Confirmed?"}
        CCheck -->|No| Block["Recording Blocked"]
        CCheck -->|Yes| Banner["Active Status Indicator Displayed<br/>(Anonymous Tracking Only)"]
    end

    subgraph Biometric Isolation Boundary
        Banner --> Det["MediaPipe Face Detector<br/>(Relative Coordinates Only)"]
        Det --> Track["Anonymous IoU Tracker<br/>(Track IDs: #1, #2...)"]
        Track --> BCheck["Biometric Vectors / Embeddings?<br/>STRICTLY PROHIBITED (0 Vectors)"]
    end

    subgraph Feature Extraction & Raw Media Purge
        BCheck --> Feat["Aggregated Feature Extraction<br/>(RMS, ZCR, VAD, IoU BBoxes)"]
        Feat --> Purge["Raw Media Purge<br/>(DELETE_RAW_MEDIA_AFTER_PROCESSING)"]
        Purge --> DB[("SQLite Database<br/>Numerical Timeline Only")]
    end

    subgraph Retention & Data Subject Rights
        DB --> Ret{"Session Age ><br/>DATA_RETENTION_DAYS?"}
        Ret -->|Yes| AutoPurge["Automated Cascade Purge<br/>(purge_expired_sessions)"]
        DB --> Right["Right-to-be-Forgotten<br/>(DELETE /api/v1/sessions/{id})"]
        Right --> HardDel["Hard Cascade Deletion<br/>(DB & Disk Artifacts)"]
    end
```

---

## 2. Core Privacy Guarantees

### 2.1 The Biometric Isolation Guarantee
> [!IMPORTANT]
> **OBSERVOX NEVER PERFORMS FACIAL RECOGNITION OR BIOMETRIC PROFILING.**
> 
> - **Zero Facial Embeddings:** The system extracts only relative bounding box coordinates `[x, y, w, h]` and confidence scores. It does **not** generate 128D/512D facial feature vectors, facial landmark meshes, or biometric templates.
> - **Anonymous Identifiers:** All detections are tracked using transient integer identifiers (`Track #1`, `Track #2`) scoped strictly to an individual recording session.
> - **No Cross-Session Re-Identification:** Track IDs reset between sessions. An individual cannot be matched or tracked across different classroom sessions based on visual data.

### 2.2 Explicit Notification and Participant Consent
Classroom recording cannot commence without affirmative confirmation:
- The user interface enforces an explicit confirmation checkbox:
  ```text
  "I confirm that classroom participants have been notified and consented to anonymous observational attendance recording in accordance with institutional privacy policies."
  ```
- Any attempt to initiate video or microphone capture without consent is rejected with a validation error.
- During active recording, a high-visibility red status banner is displayed:
  ```text
  🔴 RECORDING IN PROGRESS — ANONYMOUS FACE TRACKING ONLY (NO BIOMETRIC IDENTIFICATION)
  ```

### 2.3 Strict Local Processing & No Hidden Cloud Offloading
- All computer vision (MediaPipe) and audio feature extraction (librosa, VAD) execute **100% locally** on the host CPU/GPU.
- No raw video frames, audio recordings, or voice waveforms are transmitted over the Internet or offloaded to third-party cloud APIs.
- The optional LLM recommendation explainer (`observox.agent.llm_explainer`) operates under a strict **Zero Raw Media Disclosure Contract**: it receives only sanitized, aggregated numerical summaries (e.g. `mean_snr_db=18.5`, `activity_score=42.0`), never raw audio, video, or participant roster identities.

---

## 3. Data Lifecycle & Retention Management

```mermaid
stateDiagram-v2
    [*] --> Ingestion : Video / Audio Stream
    Ingestion --> MemoryExtraction : Real-time Processing
    MemoryExtraction --> PurgeRaw : Immediate Disk Unlink
    PurgeRaw --> NumericalStorage : Anonymized Timeline & BBoxes
    NumericalStorage --> ActiveRetention : Retention Window (1 - 90 Days)
    ActiveRetention --> AutomatedPurge : Age > DATA_RETENTION_DAYS
    ActiveRetention --> HardDelete : DELETE /api/v1/sessions/{id}
    AutomatedPurge --> [*]
    HardDelete --> [*]
```

### 3.1 Immediate Raw Media Disposal
When recorded video files are uploaded for analysis:
- Files are saved to a temporary location with restricted permissions.
- Tracking and acoustic features are extracted.
- Upon completion of processing, `DELETE_RAW_MEDIA_AFTER_PROCESSING=true` ensures the raw video container is permanently unlinked (`unlink()`) from disk.
- Only non-invertible aggregate metrics (presence intervals, acoustic energy, activity scores) persist in the database.

### 3.2 Automated Retention Purge (`purge_expired_sessions`)
- Administrators configure data retention via the `DATA_RETENTION_DAYS` setting (default: 30 days; configurable from 1 to 365 days).
- Sessions exceeding the retention threshold are automatically purged along with all associated database records and exported reports.

### 3.3 Right to be Forgotten (`DELETE /api/v1/sessions/{id}`)
Under GDPR Article 17 and institutional privacy rules, educational institutions can execute hard deletion:
- `db.delete_session(session_id)` issues an atomic cascading delete across:
  - `sessions`
  - `attendance_records`
  - `participants`
  - `tracking_events`
  - `audio_metrics`
  - `fusion_scores`
  - `recommendations`
  - `instructor_feedback`
- Associated CSV, JSON, and HTML reports residing on disk are unlinked immediately.
- A permanent entry is recorded in `audit_events` logging the deletion timestamp and actor ID.

---

## 4. Privacy Impact Assessment & Compliance Mapping

| Legal / Ethical Framework | Requirement | OBSERVOX Technical Implementation |
|---|---|---|
| **FERPA** (34 CFR § 99.30) | Student education records must not be disclosed without consent | Attendance is computed anonymously via track IDs. Manual roster mapping (`map_roster_participant`) is stored in a locally controlled SQLite database behind instructor credentials. |
| **GDPR** (Art. 5(1)(c)) | Data Minimization: Adequate, relevant, and limited to what is necessary | Raw video and audio are not retained. Only temporal bounding boxes and acoustic energy windows persist. |
| **GDPR** (Art. 5(1)(e)) | Storage Limitation: Kept no longer than necessary | Configurable `DATA_RETENTION_DAYS` with automated cascade deletion. |
| **GDPR** (Art. 17) | Right to Erasure (Right to be Forgotten) | Cascading `DELETE /api/v1/sessions/{session_id}` endpoint removes all session database records and disk exports. |
| **Ethical AI** | Avoid ungrounded cognitive/emotional surveillance | Explicit non-judgmental stance: OBSERVOX measures observable physical activity, never "internal engagement", "attention", or "comprehension". |

