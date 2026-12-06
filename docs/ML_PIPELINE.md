# MACHINE LEARNING ENGINE ARCHITECTURE & PIPELINE (PHASE 5)

## 1. Executive Summary & Epistemic Boundaries

OBSERVOX integrates machine learning models to classify observable physical activity patterns in synchronized classroom video and acoustic data.

### Critical Epistemic Boundary
> [!IMPORTANT]
> **Models in OBSERVOX classify observable physical behavioral patterns ONLY (e.g. lecture monologue vs. turn-taking discussion vs. quiet study).**
>
> In accordance with educational research and ethical AI standards, OBSERVOX models:
> - **DO NOT** predict or infer students' internal attention, concentration, focus, or cognitive engagement.
> - **DO NOT** predict or infer intelligence, understanding, or comprehension.
> - **DO NOT** perform emotion recognition or affective classification.
> - **DO NOT** predict individual student grades, exam performance, or learning outcomes.
>
> All observable activity classifications serve solely as aggregate pedagogical feedback for instructors to understand classroom session structure and discussion pacing.

---

## 2. Feature Engineering Pipeline

### 2.1 Feature Schema V1.0.0 (`FEATURE_SCHEMA_VERSION = "1.0.0"`)
Extracted from each 5.0-second synchronized window, 22 versioned numerical features capture visual structure, acoustic dynamics, cross-modal interactions, and temporal shifts:

| Index | Feature Name | Modality | Normalization / Units | Description |
| :---: | :--- | :---: | :---: | :--- |
| 1 | `vis_presence_ratio` | Vision | $[0.0, 1.0]$ | Ratio of window with active participant tracks |
| 2 | `vis_face_count` | Vision | $\ge 0$ | Average count of detected student faces per frame |
| 3 | `vis_movement_level` | Vision | $[0.0, 1.0]$ | Centroid displacement normalized by 40px reference |
| 4 | `vis_det_confidence` | Vision | $[0.0, 1.0]$ | Mean MediaPipe face detection confidence |
| 5 | `vis_track_continuity` | Vision | $[0.0, 1.0]$ | ByteTrack association stability |
| 6 | `vis_quality_score` | Vision | $[0.0, 1.0]$ | Combined blur and illumination health |
| 7 | `vis_frame_count` | Vision | $\ge 0$ | Number of sampled video frames in window |
| 8 | `aud_rms_energy` | Audio | $> 0.0$ | Root Mean Square acoustic energy |
| 9 | `aud_zero_crossing_rate` | Audio | $[0.0, 1.0]$ | High-frequency voice transition rate |
| 10 | `aud_activity_ratio` | Audio | $[0.0, 1.0]$ | VAD-confirmed speech active ratio |
| 11 | `aud_silence_ratio` | Audio | $[0.0, 1.0]$ | Ratio of acoustic frames below noise floor |
| 12 | `aud_snr_db` | Audio | $\text{dB}$ | Signal-to-noise ratio in decibels |
| 13 | `aud_clipping_ratio` | Audio | $[0.0, 1.0]$ | Percentage of clipped digital audio samples |
| 14 | `aud_vad_confidence` | Audio | $[0.0, 1.0]$ | Voice Activity Detector confidence score |
| 15 | `mod_agreement` | Fusion | $[0.0, 1.0]$ | Consensus: $1.0 - \left|v_{\text{presence}} - a_{\text{activity}}\right|$ |
| 16 | `mod_vis_aud_interaction`| Fusion | $[0.0, 1.0]$ | Cross-modal product: $v_{\text{presence}} \cdot a_{\text{activity}}$ |
| 17 | `has_visual` | Flag | $\{0, 1\}$ | Indicator of visual stream availability |
| 18 | `has_audio` | Flag | $\{0, 1\}$ | Indicator of audio stream availability |
| 19 | `delta_vis_presence` | Temporal | $[-1.0, 1.0]$ | $v_t - v_{t-1}$ (change in visual presence) |
| 20 | `delta_aud_activity` | Temporal | $[-1.0, 1.0]$ | $a_t - a_{t-1}$ (change in acoustic activity) |
| 21 | `delta_movement` | Temporal | $[-1.0, 1.0]$ | $m_t - m_{t-1}$ (change in movement level) |
| 22 | `rolling_mean_activity_3`| Temporal | $[0.0, 1.0]$ | Moving average of activity across past 3 windows |

### 2.2 Preprocessing Transformer (`MultimodalFeaturePipeline`)
- Imputation: Scikit-learn `SimpleImputer(strategy='median')` handles missing sensor signals.
- Scaling: `StandardScaler()` fits strictly on the training partition.
- Serialization: Persisted as `feature_pipeline.joblib` to guarantee identical preprocessing between training and inference environments.

---

## 3. Dataset Pipeline & Data Leakage Prevention

### 3.1 Objective Annotation Target Classes
Models predict objectively observable classroom activity patterns:
1. `lecture_presentation`: High visual presence, moderate/sustained speech monologue, low movement.
2. `interactive_discussion`: High visual presence, high turn-taking acoustic participation, moderate movement.
3. `quiet_study_or_work`: High visual presence, near-complete acoustic silence, minimal movement.
4. `break_or_transition`: Dispersed/intermittent presence, elevated movement, conversational chatter.
5. `empty_or_inactive`: Zero or near-zero presence, acoustic room noise or HVAC silence.

### 3.2 Strict Session-Level Splitting
Temporal classroom windows exhibit strong auto-correlation. Randomly shuffling adjacent windows into train and test splits causes severe **data leakage** and produces misleadingly inflated benchmark scores.

OBSERVOX prevents this via `SessionSplitter`:
```mermaid
flowchart TD
    D["Multi-Session Dataset (1,000 Windows / 25 Sessions)"] --> S["SessionSplitter (by session_id)"]
    S --> Tr["Train Split: 16 Sessions (640 Windows, 64%)"]
    S --> Val["Validation Split: 4 Sessions (160 Windows, 16%)"]
    S --> Te["Held-Out Test Split: 5 Sessions (200 Windows, 20%)"]

    Tr -. Zero Session Overlap .-> Val
    Tr -. Zero Session Overlap .-> Te
    Val -. Zero Session Overlap .-> Te
```
- Cross-validation: `GroupKFold(n_splits=5)` groups by `session_id`, ensuring no test fold ever sees windows from a training session.

---

## 4. Model Architectures & Governance

### 4.1 Evaluated Architectures
1. **Logistic Regression (Linear Baseline):** Multinomial logistic regression with L2 regularization and balanced class weighting.
2. **Random Forest (Ensemble Baseline):** 100 estimators, max depth 8, balanced class weighting.
3. **Histogram Gradient Boosting (Primary Classifier):** Scikit-learn `HistGradientBoostingClassifier`, handles non-linear interactions natively.
4. **Isolation Forest (Unsupervised Anomaly Detector):** Contamination 0.05, detects audio clipping blasts, camera obstructions, and room disruptions.

### 4.2 Runtime Graceful Fallback Mode
If no trained model bundle is present on disk, `MLInferenceEngine` automatically enters `baseline_rule_heuristic` mode without throwing exceptions or causing application downtime:
- Explicitly flags `inference_mode="baseline_rule_heuristic"`
- Maps physical feature thresholds deterministically to target categories
- Flags sensor anomalies via heuristic SNR and clipping rules

---

## 5. CLI Tooling & Workflows

### Training
```bash
# Train candidate models, perform GroupKFold CV, and save artifacts
python scripts/train.py --model-type all --num-sessions 25 --output-dir models
```

### Evaluation
```bash
# Evaluate trained model on held-out test sessions
python scripts/evaluate.py --model-dir models
```

### Real-Time Prediction
```bash
# Run prediction using trained ML model
python scripts/predict.py --model-dir models

# Force baseline heuristic fallback mode
python scripts/predict.py --force-baseline
```

