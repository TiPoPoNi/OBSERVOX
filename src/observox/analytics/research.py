"""Research mode workspace, feature distribution audit, and experiment tracking."""

from __future__ import annotations

import csv
import datetime
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
import numpy as np
import pandas as pd
from scipy import stats

from observox.config.logging_config import get_logger
from observox.intelligence.feature_engineering import FEATURE_NAMES

logger = get_logger("observox.analytics.research")


class ResearchWorkspace:
    """Provides dataset inspection, statistical distribution profiling, and experiment tracking."""

    def __init__(self, experiment_log_path: Optional[Union[str, Path]] = None) -> None:
        self.log_path = Path(experiment_log_path) if experiment_log_path else None
        self._experiments: List[Dict[str, Any]] = []

    def inspect_dataset(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Perform comprehensive data integrity and structure inspection on a dataset.

        Args:
            df: Input dataset DataFrame.

        Returns:
            Dict[str, Any]: Detailed audit summary.
        """
        num_rows, num_cols = df.shape
        missing_counts = df.isnull().sum().to_dict()
        total_missing = int(sum(missing_counts.values()))

        sessions_count = int(df["session_id"].nunique()) if "session_id" in df.columns else 1
        class_distribution = (
            df["target_pattern"].value_counts().to_dict()
            if "target_pattern" in df.columns
            else {}
        )

        return {
            "total_samples": num_rows,
            "total_features": num_cols,
            "unique_sessions": sessions_count,
            "total_missing_cells": total_missing,
            "missingness_percentage": round((total_missing / max(1, num_rows * num_cols)) * 100.0, 2),
            "class_distribution": class_distribution,
            "feature_columns": list(df.columns),
        }

    def compute_feature_distributions(
        self,
        df: pd.DataFrame,
        feature_cols: Optional[List[str]] = None,
    ) -> pd.DataFrame:
        """Calculate statistical distribution properties for multimodal features.

        Args:
            df: Input DataFrame.
            feature_cols: List of numerical columns to audit. Defaults to FEATURE_NAMES.

        Returns:
            pd.DataFrame: Tabular distribution summary with mean, std, skew, quartiles, and missingness.
        """
        cols = feature_cols or [c for c in FEATURE_NAMES if c in df.columns]
        rows: List[Dict[str, Any]] = []

        for col in cols:
            vals = df[col].dropna().to_numpy(dtype=float)
            n_vals = len(vals)
            if n_vals == 0:
                continue

            mean_val = float(np.mean(vals))
            std_val = float(np.std(vals))
            median_val = float(np.median(vals))
            min_val = float(np.min(vals))
            max_val = float(np.max(vals))
            p25 = float(np.percentile(vals, 25))
            p75 = float(np.percentile(vals, 75))
            skew_val = float(stats.skew(vals)) if std_val > 0 else 0.0
            missing = int(df[col].isnull().sum())

            rows.append({
                "feature": col,
                "count": n_vals,
                "mean": round(mean_val, 4),
                "std": round(std_val, 4),
                "median": round(median_val, 4),
                "min": round(min_val, 4),
                "p25": round(p25, 4),
                "p75": round(p75, 4),
                "max": round(max_val, 4),
                "skewness": round(skew_val, 3),
                "missing_count": missing,
            })

        return pd.DataFrame(rows)

    def log_experiment(
        self,
        experiment_id: str,
        model_name: str,
        hyperparameters: Dict[str, Any],
        metrics: Dict[str, Any],
        dataset_info: Optional[Dict[str, Any]] = None,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record an experimental run in the reproducible experiment registry.

        Args:
            experiment_id: Unique experiment name.
            model_name: Model architecture identifier.
            hyperparameters: Estimator parameters.
            metrics: Evaluation results (accuracy, F1, ROC-AUC).
            dataset_info: Information on data splits and session counts.
            notes: Optional research notes.

        Returns:
            Dict[str, Any]: Complete logged experiment record.
        """
        entry = {
            "experiment_id": experiment_id,
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "model_name": model_name,
            "hyperparameters": dict(hyperparameters),
            "metrics": dict(metrics),
            "dataset_info": dict(dataset_info or {}),
            "notes": notes or "",
        }
        self._experiments.append(entry)

        # If log path provided, append to disk
        if self.log_path:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")

        logger.info("Logged experiment '%s' (%s: acc=%.3f)", experiment_id, model_name, metrics.get("accuracy", 0.0))
        return entry

    def get_experiments(self) -> List[Dict[str, Any]]:
        """Retrieve all logged experiments in current session."""
        return list(self._experiments)

    def export_experiments_csv(self, output_path: Union[str, Path]) -> Path:
        """Export experiment registry to CSV.

        Args:
            output_path: Target CSV file path.

        Returns:
            Path: Resolved Path.
        """
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        rows = []
        for exp in self._experiments:
            m = exp["metrics"]
            rows.append({
                "experiment_id": exp["experiment_id"],
                "timestamp": exp["timestamp"],
                "model_name": exp["model_name"],
                "accuracy": m.get("accuracy", 0.0),
                "macro_f1": m.get("macro_f1", 0.0),
                "roc_auc_ovr": m.get("roc_auc_ovr", ""),
                "brier_score": m.get("brier_score", ""),
                "notes": exp.get("notes", ""),
            })

        pd.DataFrame(rows).to_csv(path, index=False)
        return path

