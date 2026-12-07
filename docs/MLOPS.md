# MLOPS & MODEL GOVERNANCE ARCHITECTURE (PHASE 11)

## 1. Executive Summary & Design Rationale

Machine learning systems operating in educational environments must adhere to strict requirements for **scientific reproducibility**, **epistemic transparency**, and **privacy preservation**.

OBSERVOX features a self-contained, enterprise-grade MLOps architecture designed for on-premise, air-gapped classroom deployments. The system provides complete experiment tracking, parameter and metric logging, model artifact governance with cryptographic SHA-256 verification, and semantic versioning, coupled with an optional **MLflow Adapter** for centralized institutional clusters.

```mermaid
flowchart TD
    subgraph 1. Experimentation & Training Tier
        DATA["Session-Split Synthetic / Real Dataset"] --> TRAIN["scripts/train.py (GroupKFold CV)"]
        TRAIN --> EXP["ExperimentTracker (observox.mlops.experiment)"]
        EXP --> PARAMS["Log Hyperparameters (seed, cv_folds, estimators)"]
        EXP --> METRICS["Log Step Metrics (Accuracy, Macro-F1, ROC-AUC)"]
        EXP --> ARTIFACTS["Log Artifacts with SHA-256 Checksums"]
    end

    subgraph 2. Optional Centralized Telemetry
        EXP --> ADAPTER{"MLflow Available?"}
        ADAPTER -->|Yes| MLFLOW["MLflow Tracking Server / Remote S3"]
        ADAPTER -->|No| LOCAL["Native File-Backed JSON Runs (Air-Gapped)"]
    end

    subgraph 3. Model Governance & Registry Tier
        ARTIFACTS --> REG["ModelRegistry (observox.mlops.registry)"]
        REG --> SEMVER["Semantic Versioning (e.g. 1.0.0 -> 1.1.0)"]
        REG --> HASH["Cryptographic Integrity Check (SHA-256)"]
        REG --> STAGE["Lifecycle State Machine: Staging -> Production -> Archived"]
    end

    subgraph 4. Safe Production Serving
        STAGE --> PROD["Production Serving (observox.intelligence.inference)"]
        PROD --> AUDIT["Immutable Audit Trail & Model Drift Monitoring"]
    end
```

---

## 2. Air-Gapped Privacy vs. Centralized MLflow Trade-Off Analysis

| Dimension | Default OBSERVOX Native Tracker | Centralized MLflow Server | OBSERVOX Architectural Resolution |
|---|---|---|---|
| **Privacy & Sovereignty** | 100% on-premise; zero network calls or credentials required. | Requires centralized server, network ingress/egress, and auth. | **Dual-Mode Adapter (`MLflowAdapter`):** Default operates completely air-gapped via zero-dependency filesystem JSON; seamlessly activates MLflow remote tracking when `mlflow` is installed and `MLFLOW_TRACKING_URI` is set. |
| **Edge Footprint** | Extremely lightweight; zero background daemons; 0 MB dependencies. | Heavy dependency graph (Gunicorn, Alembic, Flask, SQLAlchemy). | Keeps base package dependencies slim and robust on low-power classroom gateways. |
| **Artifact Integrity** | Cryptographic SHA-256 hash verified upon every model load. | Relies on external S3/MinIO/blob storage hashes. | Hardens against offline tampering or malicious artifact substitution. |
| **Audit Compliance** | Local JSON run records committed directly to institutional backups. | Ephemeral remote database runs. | Complete reproducibility guaranteed even without Internet connectivity. |

---

## 3. Core MLOps Components

### 3.1 Experiment Tracker (`observox.mlops.experiment`)
- **`Run` Lifecycle:** Tracks execution states (`RUNNING` $\to$ `FINISHED` $\vert$ `FAILED` $\vert$ `KILLED`).
- **Parameter & Metric Logging:** Logs arbitrary hyperparameters and metric trajectories over discrete validation steps:
  ```python
  from observox.mlops.experiment import get_tracker

  tracker = get_tracker()
  run = tracker.start_run("train_random_forest", experiment_name="classroom-intelligence")
  tracker.log_param("n_estimators", 100)
  tracker.log_metric("val_macro_f1", 0.895, step=1)
  tracker.log_artifact("models/activity_classifier.joblib")
  tracker.end_run()
  ```
- **Cryptographic Artifact Hashing:** Computes SHA-256 checksums for all logged artifacts, recorded inside `run.json`.

### 3.2 Model Registry & Semantic Versioning (`observox.mlops.registry`)
- **Lifecycle Stages:** Governs transitions across four formal stages:
  - `Development`: Experimental candidate models.
  - `Staging`: Validated models undergoing integration and stress testing.
  - `Production`: Actively served model in the inference engine.
  - `Archived`: Deprecated historical models preserved for longitudinal reproducibility.
- **Automatic Demotion:** Promoting a new model version to `Production` automatically demotes the previous active version to `Archived`.
- **Integrity Verification:**
  ```python
  from observox.mlops.registry import get_registry

  registry = get_registry()
  # Verify weights on disk against stored cryptographic digest
  is_valid = registry.verify_integrity("activity_classifier", version="1.0.0")
  assert is_valid, "Model file has been tampered with or corrupted!"
  ```

---

## 4. Reproducible Model Training & Quality Gate

Training is fully reproducible via [`scripts/train.py`](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/scripts/train.py):
1. **Session-Level Splitting:** Employs `SessionSplitter` (GroupKFold) ensuring windows from the same session never appear in both train and test splits, preventing temporal leakage.
2. **Multi-Model Cross-Validation:** Trains and benchmarks Logistic Regression, Random Forest, and Gradient Boosting under identical seeds.
3. **Automated Registration:** The highest-performing model is serialized, hashed, logged via `MLflowAdapter`, and registered into the `ModelRegistry` under `Production` stage.
4. **Comprehensive Evaluation:** [`scripts/evaluate.py`](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/scripts/evaluate.py) generates classification error matrices, reliability calibration curves, and out-of-distribution anomaly detection reports.

