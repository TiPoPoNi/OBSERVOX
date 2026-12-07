# PRIVACY BY DESIGN & DATA GOVERNANCE SPECIFICATION (PHASE 9)

## 1. Executive Summary & Epistemic Philosophy

OBSERVOX is architected around **Privacy-by-Design**, **Data Minimization**, and **Local-First Processing** principles commonly referenced in educational privacy frameworks (such as FERPA and GDPR). The platform functions strictly as an observational decision-support aid for educators while imposing technical controls against covert or biometric surveillance.

> [!WARNING]
> **Institutional & Legal Compliance Disclaimer:** Software architecture alone does not confer legal compliance. OBSERVOX is provided as an open-source engineering platform; educational institutions remain responsible for completing their own Data Protection Impact Assessments (DPIA), institutional review board approvals, FERPA/GDPR/COPPA legal determinations, and classroom notice/consent procedures prior to deployment.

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

## 4. Safeguard Alignment & Consent Limitations

| Privacy Principle | Scope & Intent | OBSERVOX Technical Safeguards |
|---|---|---|
| **Notice & Consent Gate** | Prevent accidental or silent recording without instructor sign-off | Capture workflows require explicit affirmative consent confirmation and persist local consent metadata (`consent_confirmed`, `consent_timestamp`). Manual attendance overrides record instructor corrections in `attendance_corrections`. |
| **Data Minimization** | Avoid retaining raw video/audio where numerical aggregates suffice | With `DELETE_RAW_MEDIA_AFTER_PROCESSING=true`, temporary media files are unlinked after feature extraction, retaining only bounded anonymous track intervals, acoustic energy windows, and aggregated scores. |
| **Storage Limitation** | Bound local retention period | Configurable `DATA_RETENTION_DAYS` (1–365 days) drives `purge_expired_sessions` cascade removal of aged records and disk exports. |
| **Session Deletion Control** | Support selective removal of local sessions | `DELETE /api/v1/sessions/{session_id}` and the Privacy Center UI execute cascading deletion (`db.delete_session`), unlink associated exports, and log deletion in `audit_events`. |
| **Epistemic & Ethical Guardrail** | Avoid ungrounded biometric or cognitive claims | Zero facial embeddings or cross-session re-identification; outputs report observable acoustic/visual presence and physical activity patterns, never internal attention, comprehension, or emotion. |

### Minor-Safety & Classroom Deployment Limitations

1. **Minors / K-12 Settings:** OBSERVOX does **not** verify participant age or legal guardian consent in software. Deploying any classroom camera or microphone tool with minors requires explicit school-district governance, guardian notification/opt-out workflows, and adherence to applicable national/local child-privacy laws before running live capture.
2. **Physical Environment Controls:** Technical banners inside Streamlit do not automatically notify students seated away from the instructor display; institutions must deploy physical classroom signage and follow institutionally approved microphone/camera placement.
3. **Demo vs. Private Separation:** Synthetic fixtures generated for evaluation (`is_demo=1`) are tagged distinctly from local sessions (`is_demo=0`) so evaluation runs are not mistaken for classroom evidence.

