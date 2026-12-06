"""Unit and integration test suite for OBSERVOX MLOps subsystem.

Validates:
- ExperimentTracker run lifecycle, parameter logging, metric steps, and artifact hashing.
- ModelRegistry registration, SHA-256 verification, and stage transitions (Staging -> Production -> Archived).
- MLflowAdapter fallback behavior when MLflow is not installed.
"""

import hashlib
import json
from pathlib import Path
import pytest

from observox.mlops.experiment import ExperimentTracker, RunStatus
from observox.mlops.registry import ModelRegistry, ModelStage
from observox.mlops.mlflow_adapter import MLflowAdapter, is_mlflow_available


@pytest.fixture
def temp_exp_dir(tmp_path: Path) -> Path:
    return tmp_path / "test_experiments"


@pytest.fixture
def temp_reg_dir(tmp_path: Path) -> Path:
    return tmp_path / "test_registry"


def test_experiment_tracker_run_lifecycle(temp_exp_dir: Path) -> None:
    tracker = ExperimentTracker(base_dir=temp_exp_dir)
    run = tracker.start_run(run_name="unit-test-run", experiment_name="test-exp", tags={"team": "qa"})

    assert run.status == RunStatus.RUNNING
    assert tracker.active_run is run

    # Log parameters
    tracker.log_param("learning_rate", 0.01)
    tracker.log_params({"epochs": 10, "optimizer": "adam"})

    # Log metrics
    tracker.log_metric("loss", 0.5, step=0)
    tracker.log_metric("loss", 0.3, step=1)
    tracker.log_metrics({"accuracy": 0.85, "f1": 0.83}, step=1)

    # Log artifact
    dummy_file = temp_exp_dir / "dummy_weights.bin"
    dummy_file.write_bytes(b"TEST_MODEL_BYTES_12345")
    digest = tracker.log_artifact(dummy_file)

    expected_hash = hashlib.sha256(b"TEST_MODEL_BYTES_12345").hexdigest()
    assert digest == expected_hash

    # End run
    tracker.end_run(RunStatus.FINISHED)
    assert tracker.active_run is None

    # Verify persisted data
    persisted = tracker.get_run("test-exp", run.run_id)
    assert persisted is not None
    assert persisted["status"] == "FINISHED"
    assert persisted["params"]["learning_rate"] == 0.01
    assert persisted["params"]["epochs"] == 10
    assert len(persisted["metric_history"]["loss"]) == 2
    assert persisted["latest_metrics"]["loss"] == 0.3
    assert persisted["artifacts"][0]["sha256"] == expected_hash

    # Test list_runs
    runs = tracker.list_runs("test-exp")
    assert len(runs) == 1
    assert runs[0]["run_id"] == run.run_id


def test_model_registry_lifecycle_and_integrity(temp_reg_dir: Path) -> None:
    registry = ModelRegistry(registry_dir=temp_reg_dir)

    dummy_model_v1 = temp_reg_dir / "model_v1.bin"
    dummy_model_v1.write_bytes(b"V1_CLASSIFIER_WEIGHTS")

    # 1. Register v1.0.0
    art_v1 = registry.register_model(
        name="pedagogical_classifier",
        version="1.0.0",
        model_file_path=dummy_model_v1,
        metrics={"macro_f1": 0.82},
        params={"estimators": 100},
        stage=ModelStage.STAGING,
        description="Candidate model for production",
    )
    assert art_v1.stage == ModelStage.STAGING
    assert registry.verify_integrity("pedagogical_classifier", "1.0.0") is True

    # 2. Promote v1.0.0 to Production
    registry.transition_stage("pedagogical_classifier", "1.0.0", ModelStage.PRODUCTION)
    prod = registry.get_production_model("pedagogical_classifier")
    assert prod is not None
    assert prod.version == "1.0.0"
    assert prod.stage == ModelStage.PRODUCTION

    # 3. Register v1.1.0 and promote to Production
    dummy_model_v2 = temp_reg_dir / "model_v2.bin"
    dummy_model_v2.write_bytes(b"V2_CLASSIFIER_WEIGHTS_IMPROVED")

    art_v2 = registry.register_model(
        name="pedagogical_classifier",
        version="1.1.0",
        model_file_path=dummy_model_v2,
        metrics={"macro_f1": 0.89},
        stage=ModelStage.PRODUCTION,
    )
    # v1.0.0 must be demoted to Archived
    art_v1_updated = registry.get_model("pedagogical_classifier", "1.0.0")
    assert art_v1_updated.stage == ModelStage.ARCHIVED

    current_prod = registry.get_production_model("pedagogical_classifier")
    assert current_prod.version == "1.1.0"
    assert registry.verify_integrity("pedagogical_classifier", "1.1.0") is True

    # Tamper with file to test integrity detection
    file_path = registry.get_artifact_path("pedagogical_classifier", "1.1.0")
    file_path.write_bytes(b"TAMPERED_WEIGHTS")
    assert registry.verify_integrity("pedagogical_classifier", "1.1.0") is False


def test_mlflow_adapter_fallback(temp_exp_dir: Path) -> None:
    """Validate MLflowAdapter fallback gracefully operates in local native mode."""
    adapter = MLflowAdapter(experiment_name="fallback-test", local_tracker=ExperimentTracker(base_dir=temp_exp_dir))
    
    # Starting a run should succeed regardless of whether mlflow is installed
    run = adapter.start_run(run_name="fallback-run", tags={"environment": "ci"})
    assert run is not None
    assert run.status == RunStatus.RUNNING

    adapter.log_param("test_mode", True)
    adapter.log_metric("eval_score", 0.95)
    adapter.end_run()

    assert run.status == RunStatus.FINISHED
    assert run.params["test_mode"] is True
    assert run.latest_metrics["eval_score"] == 0.95

