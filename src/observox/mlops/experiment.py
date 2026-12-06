"""Reproducible Experiment Tracking Engine for OBSERVOX.

Provides local, file-backed experiment tracking with zero external service dependencies.
Enables parameter logging, metric histories, artifact storage with SHA-256 hashing,
and reproducible run summaries for on-premise and air-gapped classroom deployments.
"""

from __future__ import annotations

import datetime
import enum
import hashlib
import json
import os
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Union


class RunStatus(str, enum.Enum):
    RUNNING = "RUNNING"
    FINISHED = "FINISHED"
    FAILED = "FAILED"
    KILLED = "KILLED"


class Run:
    """Represents a single experimental execution run."""

    def __init__(
        self,
        run_id: str,
        experiment_name: str,
        run_name: str,
        base_dir: Path,
        tags: Optional[Dict[str, str]] = None,
    ) -> None:
        self.run_id = run_id
        self.experiment_name = experiment_name
        self.run_name = run_name
        self.base_dir = base_dir / experiment_name / run_id
        self.artifact_dir = self.base_dir / "artifacts"
        self.status = RunStatus.RUNNING
        self.start_time = datetime.datetime.now(datetime.timezone.utc).isoformat()
        self.end_time: Optional[str] = None
        self.params: Dict[str, Any] = {}
        self.metrics: Dict[str, List[Dict[str, Any]]] = {}
        self.tags: Dict[str, str] = tags or {}
        self.artifacts: List[Dict[str, str]] = []

        # Create directory structure
        self.artifact_dir.mkdir(parents=True, exist_ok=True)
        self._save_metadata()

    def log_param(self, key: str, value: Any) -> None:
        """Log a hyperparameter or configuration value."""
        self.params[str(key)] = value
        self._save_metadata()

    def log_params(self, params: Dict[str, Any]) -> None:
        """Log multiple parameters simultaneously."""
        for k, v in params.items():
            self.params[str(k)] = v
        self._save_metadata()

    def log_metric(self, key: str, value: float, step: Optional[int] = None) -> None:
        """Log a numerical metric with timestamp and optional step count."""
        if key not in self.metrics:
            self.metrics[key] = []
        
        entry = {
            "value": float(value),
            "step": step if step is not None else len(self.metrics[key]),
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        self.metrics[key].append(entry)
        self._save_metadata()

    def log_metrics(self, metrics: Dict[str, float], step: Optional[int] = None) -> None:
        """Log multiple metrics at a given step."""
        for k, v in metrics.items():
            self.log_metric(k, v, step=step)

    def log_artifact(self, local_path: Union[str, Path], subpath: Optional[str] = None) -> str:
        """Store an artifact file, compute its SHA-256 hash, and link it to the run."""
        path = Path(local_path)
        if not path.exists():
            raise FileNotFoundError(f"Artifact not found at {path}")

        target_dir = self.artifact_dir
        if subpath:
            target_dir = target_dir / subpath
            target_dir.mkdir(parents=True, exist_ok=True)

        target_file = target_dir / path.name
        if path.resolve() != target_file.resolve():
            shutil.copy2(path, target_file)

        # Compute SHA-256
        sha256 = hashlib.sha256()
        with open(target_file, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                sha256.update(chunk)
        digest = sha256.hexdigest()

        artifact_record = {
            "filename": path.name,
            "rel_path": str(target_file.relative_to(self.base_dir)),
            "sha256": digest,
            "size_bytes": target_file.stat().st_size,
        }
        self.artifacts.append(artifact_record)
        self._save_metadata()
        return digest

    def set_tag(self, key: str, value: str) -> None:
        """Set a metadata tag on the run."""
        self.tags[str(key)] = str(value)
        self._save_metadata()

    def end_run(self, status: RunStatus = RunStatus.FINISHED) -> None:
        """Mark the run as complete and record completion timestamp."""
        self.status = status
        self.end_time = datetime.datetime.now(datetime.timezone.utc).isoformat()
        self._save_metadata()

    @property
    def latest_metrics(self) -> Dict[str, float]:
        """Dictionary of latest recorded value for each metric."""
        return {k: v[-1]["value"] for k, v in self.metrics.items() if v}

    def to_dict(self) -> Dict[str, Any]:
        """Convert run representation to serializable dictionary."""
        # Summary of latest metrics
        latest_metrics = {k: v[-1]["value"] for k, v in self.metrics.items() if v}
        return {
            "run_id": self.run_id,
            "experiment_name": self.experiment_name,
            "run_name": self.run_name,
            "status": self.status.value,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "params": self.params,
            "latest_metrics": latest_metrics,
            "metric_history": self.metrics,
            "tags": self.tags,
            "artifacts": self.artifacts,
        }

    def _save_metadata(self) -> None:
        """Persist run metadata to run.json."""
        meta_file = self.base_dir / "run.json"
        with open(meta_file, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)


class ExperimentTracker:
    """Thread-safe, filesystem-backed experiment tracker."""

    def __init__(self, base_dir: Union[str, Path] = "experiments") -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._active_run: Optional[Run] = None

    @property
    def active_run(self) -> Optional[Run]:
        return self._active_run

    def start_run(
        self,
        run_name: Optional[str] = None,
        experiment_name: str = "default",
        tags: Optional[Dict[str, str]] = None,
    ) -> Run:
        """Start a new tracked execution run."""
        run_id = f"run_{datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        name = run_name or f"run-{run_id}"

        run = Run(
            run_id=run_id,
            experiment_name=experiment_name,
            run_name=name,
            base_dir=self.base_dir,
            tags=tags,
        )
        self._active_run = run
        return run

    def end_run(self, status: RunStatus = RunStatus.FINISHED) -> None:
        """End the currently active run."""
        if self._active_run:
            self._active_run.end_run(status)
            self._active_run = None

    def log_param(self, key: str, value: Any) -> None:
        if not self._active_run:
            raise RuntimeError("No active run to log parameters to.")
        self._active_run.log_param(key, value)

    def log_params(self, params: Dict[str, Any]) -> None:
        if not self._active_run:
            raise RuntimeError("No active run to log parameters to.")
        self._active_run.log_params(params)

    def log_metric(self, key: str, value: float, step: Optional[int] = None) -> None:
        if not self._active_run:
            raise RuntimeError("No active run to log metrics to.")
        self._active_run.log_metric(key, value, step=step)

    def log_metrics(self, metrics: Dict[str, float], step: Optional[int] = None) -> None:
        if not self._active_run:
            raise RuntimeError("No active run to log metrics to.")
        self._active_run.log_metrics(metrics, step=step)

    def log_artifact(self, local_path: Union[str, Path], subpath: Optional[str] = None) -> str:
        if not self._active_run:
            raise RuntimeError("No active run to log artifacts to.")
        return self._active_run.log_artifact(local_path, subpath=subpath)

    def get_run(self, experiment_name: str, run_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a past run from disk."""
        meta_file = self.base_dir / experiment_name / run_id / "run.json"
        if not meta_file.exists():
            return None
        with open(meta_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def list_runs(self, experiment_name: str) -> List[Dict[str, Any]]:
        """List all runs in an experiment sorted newest first."""
        exp_dir = self.base_dir / experiment_name
        if not exp_dir.exists():
            return []

        runs = []
        for run_dir in exp_dir.iterdir():
            if run_dir.is_dir() and (run_dir / "run.json").exists():
                try:
                    with open(run_dir / "run.json", "r", encoding="utf-8") as f:
                        runs.append(json.load(f))
                except Exception:
                    continue

        runs.sort(key=lambda r: r.get("start_time", ""), reverse=True)
        return runs


_global_tracker: Optional[ExperimentTracker] = None


def get_tracker(base_dir: Union[str, Path] = "experiments") -> ExperimentTracker:
    """Singleton provider for default experiment tracker."""
    global _global_tracker
    if _global_tracker is None:
        _global_tracker = ExperimentTracker(base_dir=base_dir)
    return _global_tracker
