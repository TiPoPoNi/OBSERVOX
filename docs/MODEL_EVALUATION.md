# EMPIRICAL MODEL EVALUATION & CALIBRATION REPORT (PHASE 5)

## 1. Executive Summary & Synthetic Data Disclosure

This report presents empirical evaluation results for the machine learning models trained in Phase 5 to classify observable classroom activity patterns.

> [!NOTE]
> **Synthetic Development Data Disclosure:**
> In accordance with ethical machine learning standards, models were trained and benchmarked on a rigorously generated multi-session synthetic classroom dataset (1,000 windows across 25 independent sessions) using `scripts/train.py`. The reported metrics validate model convergence, feature discrimination, and pipeline robustness, but **must not be claimed as verified real-world pedagogical accuracy without consented field data.**

---

## 2. Model Comparison: 5-Fold Session-Level GroupKFold CV

Cross-validation was partitioned strictly across independent sessions (zero window leakage between folds):

| Architecture | Model Family | Mean Accuracy | Accuracy Std | Mean Macro-F1 | Macro-F1 Std | Selected |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Logistic Regression** | Linear Baseline | 95.0% | ±1.0% | 87.2% | ±4.0% | No |
| **Random Forest** | Bagging Ensemble | 95.9% | ±0.8% | 89.2% | ±2.2% | No |
| **HistGradientBoosting** | Boosting Ensemble | **96.8%** | **±1.2%** | **91.3%** | **±3.6%** | **Yes (Best)** |

*Observation:* Gradient Boosting achieved the highest discrimination across interactive turn-taking and lecture monologue patterns by modeling non-linear interactions between visual presence and vocal participation.

---

## 3. Held-Out Test Set Performance

Evaluated on 5 completely held-out sessions (200 windows) that were never seen during training or cross-validation:

### 3.1 Summary Metrics
- **Accuracy:** 96.00%
- **Macro Precision:** 96.10%
- **Macro Recall:** 94.99%
- **Macro F1-Score:** 95.44%
- **Weighted F1-Score:** 96.03%
- **Multi-Class ROC-AUC (OvR):** 0.9988
- **Multi-Class Brier Score:** 0.0662 *(low mean-squared probability error)*
- **Expected Calibration Error (ECE):** 0.0309 *(well-calibrated probabilities)*

### 3.2 Per-Class Classification Report
| Class Name | Precision | Recall | F1-Score | Support (Windows) |
| :--- | :---: | :---: | :---: | :---: |
| `break_or_transition` | 93.2% | 97.6% | 95.3% | 42 |
| `empty_or_inactive` | 100.0% | 90.0% | 94.7% | 10 |
| `interactive_discussion` | 100.0% | 97.1% | 98.5% | 69 |
| `lecture_presentation` | 89.7% | 97.2% | 93.3% | 36 |
| `quiet_study_or_work` | 97.6% | 93.0% | 95.2% | 43 |

---

## 4. Normalized Confusion Matrix

$$\begin{array}{l|ccccc}
\text{True} \backslash \text{Pred} & \text{break} & \text{empty} & \text{interactive} & \text{lecture} & \text{quiet} \\
\hline
\text{break\_or\_transition} & \mathbf{97.6\%} & 0.0\% & 0.0\% & 0.0\% & 2.4\% \\
\text{empty\_or\_inactive} & 10.0\% & \mathbf{90.0\%} & 0.0\% & 0.0\% & 0.0\% \\
\text{interactive\_discussion} & 0.0\% & 0.0\% & \mathbf{97.1\%} & 2.9\% & 0.0\% \\
\text{lecture\_presentation} & 2.8\% & 0.0\% & 0.0\% & \mathbf{97.2\%} & 0.0\% \\
\text{quiet\_study\_or\_work} & 2.3\% & 0.0\% & 0.0\% & 4.7\% & \mathbf{93.0\%} \\
\end{array}$$

---

## 5. Error Analysis & Edge Cases

Of 200 held-out windows, exactly 8 were misclassified (4.0% error rate). Analysis of error pairs reveals:
1. **Interactive Discussion $\to$ Lecture Presentation (2 errors, 25% of errors):** Occurred during brief instructor commentary pauses embedded inside a broader group discussion window.
2. **Quiet Study $\to$ Lecture Presentation (2 errors, 25% of errors):** Occurred when a student asked a brief 1-second clarifying question during quiet study, triggering a brief acoustic energy blip.
3. **Empty $\to$ Break (1 error, 12.5% of errors):** Occurred when shadows or background movement triggered an isolated false-positive visual detection in an empty room.

---

## 6. Anomaly Detection Performance (Isolation Forest)

Evaluated on synthetic anomaly injections (simulating severe camera blur, digital audio clipping, and acoustic blasting):
- **Accuracy:** 95.0%
- **Precision:** 57.1%
- **Recall:** 92.3% *(successfully catches 12 out of 13 anomalous conditions)*
- **F1-Score:** 70.6%
- **Detection Rate:** 10.5%

*Conclusion:* High anomaly recall (92.3%) ensures corrupted video frames or blown-out microphones are surfaced to educators rather than generating misleading engagement scores.

