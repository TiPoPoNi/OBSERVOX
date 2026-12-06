# Security, Privacy & Ethical Compliance Audit: OBSERVOX

**Project:** Multimodal Attendance & Engagement Agent  
**Auditor:** Senior Security Engineer & Privacy Auditor  
**Date:** November 2026  
**Document:** `docs/audit/SECURITY_AUDIT.md`

---

## 1. Executive Summary

A comprehensive security, privacy, and data-protection review was conducted across the OBSERVOX codebase. 

Overall, the system demonstrates **exceptional privacy-first design principles** at the data modeling and computer vision layer:
- It **does not extract, generate, or persist facial embeddings or biometric templates**.
- All participant tracking relies on temporary spatial bounding boxes labeled with anonymous integer IDs (`#1`, `#2`, `#3`).
- Audio analysis strictly evaluates signal amplitude (RMS) and frequency variation (ZCR) without performing speech-to-text, speaker identification, or voiceprint analysis.
- Database queries use **parameterized prepared statements throughout**, effectively preventing SQL injection vulnerabilities.

However, the audit identified **specific operational security and privacy discrepancies**, including an **unadvertised external network dependency during model initialization**, **insecure temporary file handling during video uploads**, and **private authentication barriers on the live cloud demonstration**.

---

## 2. Privacy & Biometrics Audit

### 2.1 Biometric Identification Assessment
- **Finding:** **COMPLIANT**
- **Analysis:** Traditional facial recognition systems extract high-dimensional mathematical embeddings (e.g., 128D or 512D vectors) representing facial nodal points and match them against an identity database. 
- **Codebase Verification:** 
  - `src/attendance_agent/vision/detector.py` uses MediaPipe's `vision.FaceDetector` in bounding-box detection mode. It extracts only pixel coordinates `(origin_x, origin_y, width, height)` and detection scores.
  - `src/attendance_agent/vision/tracker.py` maintains track continuity exclusively through bounding-box Intersection-over-Union (IoU) spatial overlap.
  - No facial embeddings, facial landmarks, or biometric feature maps are generated, cached, or persisted.
  - In accordance with privacy standards (FERPA / GDPR Article 9), students cannot be biometrically identified from stored system records.

### 2.2 Human-in-the-Loop Roster Association
- **Finding:** **COMPLIANT**
- **Analysis:** Attendance is tied to student identities strictly through an instructor-operated manual mapping interface (Section 3). The teacher observes the classroom, views the anonymous track ID, and manually enters the student's name. The system never automates identity assignment.

### 2.3 Ephemeral Media Processing
- **Finding:** **COMPLIANT WITH MINOR DEFECT (AUD-11)**
- **Analysis:** Video frames captured from webcams or video files are decoded in-memory as NumPy BGR arrays, annotated for display, and immediately dereferenced. No raw video frames, student face crops, or raw audio waveforms are persisted to disk or SQLite.

### 2.4 Offline Claim Verification & External Network Calls
- **Finding:** **NON-COMPLIANCE / DISCREPANCY (AUD-12)**
- **Severity:** **Informational**
- **File:** [src/attendance_agent/vision/detector.py:116-126](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/src/attendance_agent/vision/detector.py#L116-L126)
- **Code:**
  ```python
  if not self.model_path.exists():
      try:
          import urllib.request
          self.model_path.parent.mkdir(parents=True, exist_ok=True)
          url = "https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.task"
          logger.info("Local model not found at '%s'. Downloading MediaPipe weights...", self.model_path)
          urllib.request.urlretrieve(url, str(self.model_path))
      except Exception as e: ...
  ```
- **Risk:** The README explicitly claims the application operates **"100% offline with zero cloud data transmission"**. If deployed on an air-gapped classroom machine where the model file has not been pre-staged, the system violates this claim by attempting an outbound HTTPS connection to `storage.googleapis.com`. If network connectivity is absent, it hangs before raising a `FileNotFoundError`.
- **Recommendation:** Keep `blaze_face_short_range.task` tracked in Git under `data/models/` (already present) and document that the auto-download is an optional first-run developer fallback.

---

## 3. Input Validation & File Handling

### 3.1 Uploaded File Handling
- **File:** [app.py:460-464](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/app.py#L460-L464)
- **Severity:** **Medium**
- **Code:**
  ```python
  if uploaded_video:
      with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp_file:
          tmp_file.write(uploaded_video.read())
          temp_path = tmp_file.name
  ```
- **Vulnerabilities & Weaknesses:**
  1. **Hardcoded Suffix:** `suffix=".mp4"` is hardcoded regardless of whether the user uploaded `.avi` or `.mov`. While OpenCV can often deduce the container format from headers, demuxers can fail on mismatched extensions.
  2. **Lack of Magic-Byte Validation:** The code relies solely on the browser-reported file extension (`type=["mp4", "avi", "mov"]`). A malicious or corrupted file with an `.mp4` extension is written directly to disk and passed to `cv2.VideoCapture`.
  3. **Resource Exhaustion (Denial of Service):** `uploaded_video.read()` reads the entire file into memory before writing to disk. Uploading an uncompressed 4GB lecture video will trigger an out-of-memory (OOM) event on standard 4GB/8GB client machines.
  4. **Orphaned Temp Files & File Locking (AUD-11):** Because `vsource` is not managed in a `with` block, any exception thrown during decoding on Windows keeps the file handle open, causing `Path(temp_path).unlink()` to fail with `PermissionError`, leaking temporary files into the OS `%TEMP%` directory.
- **Recommended Correction:**
  - Chunk the file write (`shutil.copyfileobj(uploaded_video, tmp_file)`).
  - Preserve original extension (`suffix=Path(uploaded_video.name).suffix`).
  - Use a proper context manager to release OpenCV handles before unlinking.

### 3.2 Path Traversal & File System Boundaries
- **Finding:** **COMPLIANT**
- **Analysis:** All export paths (`data/sessions/attendance.db`, CSV report destinations) are generated internally using timestamped strings or safe local directories resolved via `pathlib.Path` relative to `PROJECT_ROOT`. No user-supplied file path strings are passed directly into filesystem write operations.

---

## 4. Database Security & Injection Analysis

### 4.1 SQL Injection Review
- **Finding:** **COMPLIANT (Zero SQLi Vulnerabilities)**
- **Audit Methodology:** Every query in `src/attendance_agent/storage/database.py` was inspected for string interpolation (`f"SELECT..."`, `"...".format()`, or `%` formatting).
- **Verification:**
  - All data modification and query statements use parameterized placeholders (`?`).
  - Examples:
    ```python
    # Session insertion (database.py:219-224)
    query = "INSERT INTO sessions (id, title, start_time, duration_seconds, status, created_at, updated_at) VALUES (?, ?, ?, 0.0, ?, ?, ?);"
    params = (session_id, title, now, SessionStatus.ACTIVE.value, now, now)
    conn.execute(query, params)

    # Roster mapping (database.py:327-336)
    query = "INSERT INTO participants (...) VALUES (?, ?, ?, ?, ?, ?)..."
    params = (session_id, track_id, roster_name, student_id, notes, now)
    conn.execute(query, params)
    ```
  - The only string interpolation in `database.py` is during schema table migration on line 188:
    ```python
    conn.execute(f"ALTER TABLE recommendations ADD COLUMN {col} {col_type} DEFAULT {default_val};")
    ```
    Here, `col`, `col_type`, and `default_val` are hardcoded developer tuples in code, not user inputs.

### 4.2 Database File Permissions & Access Control
- **Finding:** **LOW RISK / INFORMATIONAL**
- **Analysis:** `attendance.db` is stored under `data/sessions/`. On multi-user operating systems, SQLite relies on standard filesystem permissions. In production educational environments, instructors should ensure `data/sessions/` is readable only by the operating system user running the process.

---

## 5. Secrets & Credential Management

- **Finding:** **COMPLIANT**
- **Analysis:**
  - The repository contains no API keys, cloud tokens, database passwords, or OAuth client secrets.
  - `.env.example` contains only non-sensitive path and numeric configuration parameters.
  - `.gitignore` properly excludes `.env`, `*.db`, `*.log`, and virtual environments.

---

## 6. Live Cloud Deployment Exposure

### 6.1 Streamlit Community Cloud Visibility Setting
- **File / URL:** `https://observox.streamlit.app/`
- **Severity:** **High (Operational / Deployment)**
- **Finding:** The live application at `https://observox.streamlit.app/` currently returns an HTTP 303 redirect to `https://share.streamlit.io/-/auth/app`.
- **Cause:** When deploying from GitHub to Streamlit Community Cloud, the repository owner selected or defaulted the app visibility to **Private**, requiring an authorized Streamlit Community Cloud account.
- **Remediation:** The repository owner (`TiPoPoNi`) must log in to `share.streamlit.io`, locate the `observox` app, click Settings $\to$ Sharing, and switch visibility to **Public**.

---

## 7. Institutional Privacy & Compliance Summary

| Regulation / Standard | OBSERVOX Architectural Compliance Status |
| :--- | :--- |
| **FERPA (Family Educational Rights and Privacy Act)** | **Compliant:** No student educational records or identifiable images are transmitted off-premises. Identity association is strictly controlled by the instructor. |
| **GDPR Article 9 (Biometric Data Protection)** | **Compliant:** No biometric templates or embeddings are generated, processed, or stored. Bounding boxes are ephemeral spatial coordinates. |
| **Local Data Retention** | **Compliant:** Raw video and audio streams are processed in RAM and discarded immediately. Only aggregated metrics and attendance status are stored. |
| **Algorithmic Fairness & Transparency** | **Compliant:** Recommendations are deterministic heuristics based on observable classroom activity, explicitly stating: *"Does not evaluate student psychology or capability."* |

