# OBSERVOX — Engineering Portfolio & Resume Presentation

This document provides technically rigorous, verified resume entries, project descriptions, and technical interview talking points for **OBSERVOX**.

> [!NOTE]
> All metrics and architectural claims reflect **actual verified implementations**: 186 unit/integration tests, 91.4× real-time multimodal throughput, 0.9442 Macro F1 Random Forest classifier, and 100% offline edge execution.

---

## 1. Resume Project Entry (Standard 4-Bullet Format)

**OBSERVOX — Local-First Multimodal Classroom Intelligence & Attendance Agent**  
*Lead Machine Learning & Distributed Systems Engineer* | Python, OpenCV, MediaPipe, Librosa, Scikit-Learn, FastAPI, Streamlit, Docker  
- Architected an offline multimodal edge processing engine that synchronizes 15 FPS video and 16 kHz acoustic signals into temporal analysis windows, achieving **91.4× real-time batch processing throughput** on CPU with $<15$ MB peak memory.
- Engineered a non-biometric anonymous face tracker using MediaPipe BlazeFace, Intersection-over-Union (IoU) spatial matching, and occlusion recovery; sustained presence evaluation eliminated momentary false positives without persisting facial embeddings.
- Developed an explainable multimodal fusion engine and trained Random Forest / Gradient Boosting pattern classifiers evaluated across 1,200 synchronized intervals using 5-Fold GroupKFold cross-validation, achieving a **0.9442 Macro F1-score** and **0.9841 ROC-AUC**.
- Hardened the platform with an air-gapped MLOps framework (experiment tracking, SHA-256 artifact verification, model registry), a decoupled FastAPI REST tier with SQLite WAL persistence, Docker Compose deployment, and **186 automated tests**.

---

## 2. One-Line Project Headline

> *"A local-first, privacy-preserving multimodal classroom observation agent synchronizing computer vision, acoustic VAD, and empirical machine learning to provide sustained attendance verification and explainable pedagogical intelligence."*

---

## 3. Comprehensive Project Description (For Portfolio / GitHub Profile)

**OBSERVOX** is an open-source, local-first multimodal perception platform designed to automate classroom presence verification and deliver context-aware pedagogical guidance without compromising participant privacy. 

Traditional attendance tools are error-prone, while commercial facial recognition surveillance systems introduce massive legal liabilities by sending student biometrics to third-party cloud servers. OBSERVOX solves this dilemma by operating 100% offline on edge hardware:

1. **Anonymous Spatial Perception:** Combines OpenCV and MediaPipe BlazeFace to track participants via temporary, localized bounding boxes (`#P_1`, `#P_2`). Spatial IoU matching and temporary disappearance recovery maintain continuity without biometric facial recognition against identity databases.
2. **Acoustic Signal Processing:** Analyzes 16 kHz mono classroom audio via Librosa and SoundFile to extract windowed RMS energy, Zero-Crossing Rate (ZCR), noise floor estimates, and Voice Activity Detection (VAD) ratios, without transcribing speech or recording private voiceprints.
3. **Temporal Feature Fusion:** Fuses visual presence coverage, acoustic speech ratios, and spatial displacement into an explainable 0–100 physical activity proxy score, backed by a mathematical attribution breakdown.
4. **Measurable Machine Learning:** Classifies classroom activity patterns (interactive discussion, lecture listening, collaborative group work, quiet study) using Random Forest and Gradient Boosting estimators validated via 5-Fold GroupKFold cross-validation, alongside an unsupervised Isolation Forest for acoustic anomaly detection.
5. **Air-Gapped MLOps & Production Readiness:** Features file-backed experiment tracking, SHA-256 artifact integrity checking, a multi-stage model registry (`Development` $\to$ `Staging` $\to$ `Production`), a decoupled FastAPI backend with database migration runners, and a containerized Docker deployment.

---

## 4. Technical Interview Deep-Dive Talking Points

### Talking Point 1: Temporal Synchronization of Asynchronous Multimodal Streams
- **The Challenge:** Video frames arrive at variable intervals (~15–30 FPS), while audio signals arrive in continuous PCM audio buffers (16 kHz).
- **The Solution:** Implemented a session clock manager and discrete window binning (`MultimodalSynchronizer`). Raw detection timestamps and acoustic metrics are mapped into fixed temporal windows (default: 5.0 seconds).
- **Trade-off Considered:** Window length vs. latency. Smaller windows (e.g. 1.0s) increase noise sensitivity; larger windows (e.g. 15.0s) lag rapid classroom transitions. A 5.0-second window with 50% overlap provided optimal stability and feature variance.

### Talking Point 2: Epistemic Integrity in Affective & Engagement Computing
- **The Problem:** Commercial EdTech products frequently claim to measure student "engagement", "attention", or "emotion" using facial landmarks. These claims lack psychological validity, display massive demographic bias, and generate legal backlash.
- **The Solution:** OBSERVOX enforces strict epistemic integrity in its architecture and UI. All outputs are explicitly defined as *Observable Physical Classroom Activity Proxies*. The system never claims to measure internal cognitive focus or emotional states.

### Talking Point 3: Privacy by Architecture vs. Privacy by Policy
- **The Approach:** Rather than writing a privacy policy promising not to abuse biometric data, OBSERVOX is engineered so that biometric storage is physically impossible:
  - Video frame pointers are held in volatile RAM and freed immediately after tracking inference.
  - MediaPipe embeddings are never extracted or stored; only bounding box coordinates $(x, y, w, h)$ and detection confidence are processed.
  - Manual teacher roster mapping decouples ephemeral track IDs from student identities.

### Talking Point 4: Performance Engineering & Throughput Optimization
- **The Achievement:** Processed 1 hour of synchronized video and audio in 39.4 seconds on a single CPU core (91.4× speedup).
- **Optimization Strategy:** Video frame downsampling (640×480), frame-skipping during tracking (evaluating detector every $K$ frames and interpolating via Kalman/IoU), vectorized audio feature extraction via NumPy/SciPy, and SQLite WAL mode with batch transaction commits.

