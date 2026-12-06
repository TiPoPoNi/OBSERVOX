"""Model evaluation, calibration diagnostics, and error analysis."""

from __future__ import annotations

import collections
import math
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np
from scipy import stats
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
    roc_auc_score,
)

from observox.config.logging_config import get_logger

logger = get_logger("observox.intelligence.evaluation")


def evaluate_classifier(
    y_true: Union[List[str], np.ndarray],
    y_pred: Union[List[str], np.ndarray],
    y_prob: Optional[np.ndarray] = None,
    classes: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Calculate comprehensive evaluation metrics for multiclass activity pattern predictions.

    Args:
        y_true: Ground truth string labels.
        y_pred: Predicted string labels.
        y_prob: Predicted probability matrix with shape (N, num_classes).
        classes: Ordered list of class label strings.

    Returns:
        Dict[str, Any]: Structured metrics including accuracy, macro/weighted F1,
                        per-class metrics, confusion matrix, ROC-AUC, and calibration.
    """
    y_true_arr = np.asarray(y_true)
    y_pred_arr = np.asarray(y_pred)

    if classes is None:
        classes = sorted(list(set(y_true_arr) | set(y_pred_arr)))

    acc = float(accuracy_score(y_true_arr, y_pred_arr))

    # Macro & Weighted metrics
    prec_macro, rec_macro, f1_macro, _ = precision_recall_fscore_support(
        y_true_arr, y_pred_arr, average="macro", zero_division=0, labels=classes
    )
    prec_weighted, rec_weighted, f1_weighted, _ = precision_recall_fscore_support(
        y_true_arr, y_pred_arr, average="weighted", zero_division=0, labels=classes
    )

    # Per-class metrics
    p_class, r_class, f1_class, sup_class = precision_recall_fscore_support(
        y_true_arr, y_pred_arr, average=None, zero_division=0, labels=classes
    )
    per_class_dict: Dict[str, Dict[str, float]] = {}
    for i, c_name in enumerate(classes):
        per_class_dict[c_name] = {
            "precision": round(float(p_class[i]), 4),
            "recall": round(float(r_class[i]), 4),
            "f1": round(float(f1_class[i]), 4),
            "support": int(sup_class[i]),
        }

    # Confusion matrix
    cm = confusion_matrix(y_true_arr, y_pred_arr, labels=classes)
    cm_norm = confusion_matrix(y_true_arr, y_pred_arr, labels=classes, normalize="true")

    # Multi-class ROC-AUC (one-vs-rest) if probabilities provided
    roc_auc = None
    brier_score = None
    ece = None

    if y_prob is not None and len(classes) > 1:
        try:
            # Map labels to integer indices
            class_to_idx = {c: i for i, c in enumerate(classes)}
            y_true_idx = np.array([class_to_idx[c] for c in y_true_arr])

            roc_auc = float(
                roc_auc_score(
                    y_true_idx,
                    y_prob,
                    multi_class="ovr",
                    average="macro",
                    labels=list(range(len(classes))),
                )
            )

            # Multiclass Brier score: mean squared distance to one-hot target
            y_one_hot = np.zeros_like(y_prob)
            for i, idx in enumerate(y_true_idx):
                y_one_hot[i, idx] = 1.0
            brier_score = float(np.mean(np.sum((y_prob - y_one_hot) ** 2, axis=1)))

            # Expected Calibration Error (ECE) with 10 bins
            confidences = np.max(y_prob, axis=1)
            accuracies = (y_pred_arr == y_true_arr).astype(float)
            bin_boundaries = np.linspace(0, 1, 11)
            ece_val = 0.0
            for b in range(10):
                bin_mask = (confidences > bin_boundaries[b]) & (confidences <= bin_boundaries[b + 1])
                if np.sum(bin_mask) > 0:
                    bin_acc = np.mean(accuracies[bin_mask])
                    bin_conf = np.mean(confidences[bin_mask])
                    ece_val += (np.sum(bin_mask) / len(confidences)) * abs(bin_acc - bin_conf)
            ece = float(ece_val)
        except Exception as exc:
            logger.debug("Could not compute probability-based metrics: %s", exc)

    return {
        "accuracy": round(acc, 4),
        "macro_precision": round(float(prec_macro), 4),
        "macro_recall": round(float(rec_macro), 4),
        "macro_f1": round(float(f1_macro), 4),
        "weighted_precision": round(float(prec_weighted), 4),
        "weighted_recall": round(float(rec_weighted), 4),
        "weighted_f1": round(float(f1_weighted), 4),
        "classes": list(classes),
        "per_class": per_class_dict,
        "confusion_matrix": cm.tolist(),
        "confusion_matrix_normalized": np.round(cm_norm, 4).tolist(),
        "roc_auc_ovr": round(roc_auc, 4) if roc_auc is not None else None,
        "brier_score": round(brier_score, 4) if brier_score is not None else None,
        "expected_calibration_error": round(ece, 4) if ece is not None else None,
    }


def evaluate_anomaly_detector(
    y_true: Union[List[int], np.ndarray],
    y_pred: Union[List[int], np.ndarray],
) -> Dict[str, Any]:
    """Calculate evaluation metrics for anomaly detection (1 = anomaly, 0 = normal)."""
    y_true_arr = np.asarray(y_true, dtype=int)
    y_pred_arr = np.asarray(y_pred, dtype=int)

    acc = float(accuracy_score(y_true_arr, y_pred_arr))
    p, r, f1, _ = precision_recall_fscore_support(
        y_true_arr, y_pred_arr, average="binary", zero_division=0
    )
    detection_rate = float(np.mean(y_pred_arr))

    return {
        "accuracy": round(acc, 4),
        "precision": round(float(p), 4),
        "recall": round(float(r), 4),
        "f1": round(float(f1), 4),
        "detection_rate": round(detection_rate, 4),
    }


def analyze_classification_errors(
    y_true: Union[List[str], np.ndarray],
    y_pred: Union[List[str], np.ndarray],
    top_n: int = 5,
) -> List[Dict[str, Any]]:
    """Identify the most frequent misclassification error pairs."""
    y_true_arr = np.asarray(y_true)
    y_pred_arr = np.asarray(y_pred)

    error_counts: collections.Counter = collections.Counter()
    total_errors = 0

    for yt, yp in zip(y_true_arr, y_pred_arr):
        if yt != yp:
            error_counts[(str(yt), str(yp))] += 1
            total_errors += 1

    results = []
    for (true_cls, pred_cls), cnt in error_counts.most_common(top_n):
        pct = (cnt / total_errors) * 100.0 if total_errors > 0 else 0.0
        results.append(
            {
                "ground_truth": true_cls,
                "predicted": pred_cls,
                "count": cnt,
                "percentage_of_errors": round(pct, 1),
            }
        )

    return results


def compute_confidence_intervals(
    scores: List[float],
    confidence: float = 0.95,
) -> Tuple[float, float, float]:
    """Calculate mean and confidence interval across cross-validation folds.

    Returns:
        Tuple[float, float, float]: (mean, ci_lower, ci_upper)
    """
    arr = np.asarray(scores, dtype=float)
    n = len(arr)
    if n <= 1:
        m = float(arr[0]) if n == 1 else 0.0
        return m, m, m

    mean = float(np.mean(arr))
    sem = float(stats.sem(arr))
    margin = float(sem * stats.t.ppf((1.0 + confidence) / 2.0, df=n - 1))
    return round(mean, 4), round(mean - margin, 4), round(mean + margin, 4)

