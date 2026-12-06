# RESEARCH WORKSPACE & EXPERIMENTAL BENCHMARKING PLATFORM

## 1. Overview & Research Philosophy

The OBSERVOX Research Workspace (`observox.analytics.research.ResearchWorkspace`) provides educational data scientists and multimodal AI researchers with a reproducible environment for dataset inspection, statistical profiling, model comparison, and experiment tracking.

Classroom AI research often suffers from irreproducible benchmarks, temporal data leakage, and ungrounded claims regarding cognitive state detection. The Research Workspace enforces strict methodological standards:

```mermaid
flowchart TD
    subgraph Raw Classroom Data
        S["Synchronized Sessions (SQLite)"] --> FE["22-Feature Extractor<br/>(feature_engineering.py)"]
        FE --> DF["Multimodal DataFrame<br/>(22 Features + Session ID + Ground Truth)"]
    end

    subgraph Research Workspace Engine
        DF --> RW["ResearchWorkspace<br/>(research.py)"]
        RW --> IN["inspect_dataset()<br/>Shape, Sessions, Missingness, Labels"]
        RW --> ST["compute_feature_distributions()<br/>Mean, Std, Quartiles, Skewness"]
    end

    subgraph Experimental Benchmarking
        DF --> SS["SessionSplitter<br/>(Zero-Leakage Partition)"]
        SS --> M1["Baseline LR"]
        SS --> M2["Random Forest"]
        SS --> M3["Gradient Boosting"]
        M1 --> EV["MultimodalEvaluator<br/>Accuracy, Macro-F1, ECE, Brier"]
        M2 --> EV
        M3 --> EV
    end

    subgraph Experiment Registry
        EV --> LOG["log_experiment()<br/>(JSONL Persistent Ledger)"]
        LOG --> CSV["export_experiments_csv()<br/>Publication-Ready Summary"]
    end
```

---

## 2. Dataset Inspection & Integrity Auditing

Before training or evaluating models, researchers must verify data integrity and class balance across recording sessions.

### 2.1 Inspection API
```python
from observox.analytics.research import ResearchWorkspace
import pandas as pd

workspace = ResearchWorkspace(experiment_log_path="experiments/registry.jsonl")
df = pd.read_csv("data/multimodal_classroom_features.csv")

audit = workspace.inspect_dataset(df)
print(audit)
```

### 2.2 Output Schema
The returned inspection dictionary includes:
- `total_samples`: Total rows (analysis windows).
- `unique_sessions`: Number of independent classroom recordings.
- `session_list`: Identifier of each distinct recording session.
- `target_distribution`: Sample counts per activity pattern category (e.g. `lecture_presentation`, `interactive_discussion`, `quiet_individual_work`, `transition_period`).
- `feature_columns`: List of confirmed numerical feature names matching the 22-feature schema.
- `missing_values`: Key-value map of missing entry counts per feature column.

---

## 3. Statistical Distribution Profiling

The workspace calculates non-parametric and parametric distribution statistics across all 22 multimodal feature columns:

### 3.1 Profile Generation
```python
dist_df = workspace.compute_feature_distributions(df)
print(dist_df.head())
```

### 3.2 Metrics Computed Per Feature
For each of the 22 standardized signals (such as `vis_presence_ratio`, `aud_energy_mean`, `aud_vad_speech_ratio`, `fusion_agreement_score`):
- `count`: Valid sample count.
- `missing_count`: Total null/NaN values.
- `mean`: Arithmetic average ($\mu$).
- `std`: Standard deviation ($\sigma$).
- `min`: Minimum observed value.
- `p25`: 25th percentile (1st quartile).
- `median`: 50th percentile (median).
- `p75`: 75th percentile (3rd quartile).
- `max`: Maximum observed value.
- `skewness`: Fisher-Pearson coefficient of skewness ($g_1$), quantifying asymmetry in feature distributions.

---

## 4. Model Comparison & Experiment Registry

Researchers can benchmark competing architectures under strict cross-session validation and maintain an append-only JSONL experiment registry.

### 4.1 Logging an Experiment
```python
entry = workspace.log_experiment(
    experiment_id="exp-20261102-01",
    model_name="gradient_boosting",
    hyperparameters={
        "max_iter": 150,
        "learning_rate": 0.08,
        "max_leaf_nodes": 31,
    },
    metrics={
        "accuracy": 0.960,
        "macro_f1": 0.954,
        "weighted_f1": 0.960,
        "roc_auc": 0.9988,
        "ece": 0.0309,
    },
    notes="Trained on session-split synthetic classroom dataset v1.0.0",
)
```

### 4.2 Querying and Exporting
```python
# Retrieve all recorded experiments
experiments = workspace.get_experiments()

# Export flat tabular benchmark comparison to CSV
workspace.export_experiments_csv(Path("benchmarks/experiment_runs.csv"))
```

---

## 5. Privacy, Ethics & IRB Guidelines for Researchers

When utilizing OBSERVOX for academic studies, researchers must comply with data protection regulations (FERPA, GDPR) and Institutional Review Board (IRB) requirements:

1. **Strict De-identification:**
   - Raw facial images and video streams must not be stored in training datasets.
   - Spatial coordinates must use relative bounding box coordinates without biometric identity embeddings.

2. **No Mind-Reading Claims:**
   - Research publications using this dataset must describe models as classifying **observable multimodal classroom activity patterns** (e.g. vocal exchange vs. monologue), never as predicting "internal student engagement", "cognitive mastery", or "affective state".

3. **Temporal Partitioning Obligation:**
   - Always evaluate models using `SessionSplitter` (partitioning strictly by `session_id`). Cross-validation that randomly shuffles windows within the same session introduces severe autocorrelation leakage and yields misleadingly inflated benchmark scores.

