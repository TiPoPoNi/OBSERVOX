"""MLflow Adapter for OBSERVOX.

Provides an optional bridge to MLflow when installed in enterprise environments,
while ensuring zero hard dependency on the mlflow package for local on-premise execution.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, Optional, Union

from observox.mlops.experiment import ExperimentTracker, Run, RunStatus, get_tracker

logger = logging.getLogger(__name__)

_MLFLOW_AVAILABLE: Optional[bool] = None


def is_mlflow_available() -> bool:
    """Check dynamically if the mlflow package is installed."""
    global _MLFLOW_AVAILABLE
    if _MLFLOW_AVAILABLE is None:
        try:
            import mlflow  # noqa: F401
            _MLFLOW_AVAILABLE = True
        except ImportError:
            _MLFLOW_AVAILABLE = False
    return _MLFLOW_AVAILABLE


class MLflowAdapter:
    """Dual-mode experiment tracking adapter.

    If MLflow is installed and configured, it mirrors parameter, metric, and artifact
    logging to MLflow Tracking Server or local mlruns while maintaining internal
    reproducible JSON experiment tracking. If MLflow is not installed, it operates
    seamlessly via the native filesystem-backed ExperimentTracker without throwing errors.
    """

    def __init__(
        self,
        tracking_uri: Optional[str] = None,
        experiment_name: str = "observox-intelligence",
        local_tracker: Optional[ExperimentTracker] = None,
    ) -> None:
        self.experiment_name = experiment_name
        self.local_tracker = local_tracker or get_tracker()
        self.is_connected = is_mlflow_available()
        self._mlflow_run = None

        if self.is_connected:
            try:
                import mlflow
                if tracking_uri:
                    mlflow.set_tracking_uri(tracking_uri)
                mlflow.set_experiment(experiment_name)
                logger.info(f"Connected to MLflow tracking: {tracking_uri or 'default'}")
            except Exception as e:
                logger.warning(f"Failed to initialize MLflow client ({e}). Operating in native mode.")
                self.is_connected = False
        else:
            logger.info("MLflow not installed. Operating with native zero-dependency ExperimentTracker.")

    def start_run(
        self,
        run_name: Optional[str] = None,
        tags: Optional[Dict[str, str]] = None,
    ) -> Run:
        """Start run locally and in MLflow if available."""
        local_run = self.local_tracker.start_run(
            run_name=run_name,
            experiment_name=self.experiment_name,
            tags=tags,
        )

        if self.is_connected:
            try:
                import mlflow
                self._mlflow_run = mlflow.start_run(run_name=run_name, tags=tags)
            except Exception as e:
                logger.warning(f"MLflow start_run failed: {e}")

        return local_run

    def log_param(self, key: str, value: Any) -> None:
        self.local_tracker.log_param(key, value)
        if self.is_connected:
            try:
                import mlflow
                mlflow.log_param(key, value)
            except Exception as e:
                logger.warning(f"MLflow log_param failed: {e}")

    def log_params(self, params: Dict[str, Any]) -> None:
        self.local_tracker.log_params(params)
        if self.is_connected:
            try:
                import mlflow
                mlflow.log_params(params)
            except Exception as e:
                logger.warning(f"MLflow log_params failed: {e}")

    def log_metric(self, key: str, value: float, step: Optional[int] = None) -> None:
        self.local_tracker.log_metric(key, value, step=step)
        if self.is_connected:
            try:
                import mlflow
                mlflow.log_metric(key, value, step=step)
            except Exception as e:
                logger.warning(f"MLflow log_metric failed: {e}")

    def log_metrics(self, metrics: Dict[str, float], step: Optional[int] = None) -> None:
        self.local_tracker.log_metrics(metrics, step=step)
        if self.is_connected:
            try:
                import mlflow
                mlflow.log_metrics(metrics, step=step)
            except Exception as e:
                logger.warning(f"MLflow log_metrics failed: {e}")

    def log_artifact(self, local_path: Union[str, Path], subpath: Optional[str] = None) -> str:
        digest = self.local_tracker.log_artifact(local_path, subpath=subpath)
        if self.is_connected:
            try:
                import mlflow
                mlflow.log_artifact(str(local_path), artifact_path=subpath)
            except Exception as e:
                logger.warning(f"MLflow log_artifact failed: {e}")
        return digest

    def end_run(self, status: RunStatus = RunStatus.FINISHED) -> None:
        self.local_tracker.end_run(status)
        if self.is_connected and self._mlflow_run:
            try:
                import mlflow
                mlflow.end_run()
                self._mlflow_run = None
            except Exception as e:
                logger.warning(f"MLflow end_run failed: {e}")

