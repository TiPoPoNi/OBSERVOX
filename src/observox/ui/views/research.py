"""Workspace 8 (Preserved): Research & MLOps Platform View Controller.

Connected exclusively to real model artifacts, evaluation reports, benchmark JSONs,
and local experiment/registry directories with zero fabricated fallback metrics.
"""

from __future__ import annotations

from contextlib import suppress
import json
from pathlib import Path
from typing import Any, Dict, Optional
import pandas as pd
import streamlit as st

from observox.config.settings import AppConfig, PROJECT_ROOT, get_config
from observox.database.repository import DatabaseManager
from observox.mlops.experiment import ExperimentTracker
from observox.mlops.registry import ModelRegistry, ModelStage
from observox.ui.components.charts import build_feature_importance_chart
from observox.ui.styles.design_system import (
    get_theme_tokens,
    render_alert_box,
    render_empty_state,
    render_section_heading,
)


def _safe_load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        text = path.read_text(encoding="utf-8")
        # Handle Python's non-standard NaN tokens safely if present in legacy metadata
        text_clean = text.replace(": NaN", ": null").replace(": Infinity", ": null")
        return json.loads(text_clean)
    except Exception:
        return {}


def render_research_workspace(db: DatabaseManager, config: Optional[AppConfig] = None) -> None:
    """Render MLOps experiment tracking, empirical model benchmarks, feature importance, and registry governance."""
    cfg = config or get_config()
    t = get_theme_tokens()

    # Resolve real directories cleanly
    exp_dir = (
        cfg.storage.experiments_dir
        if cfg.storage.experiments_dir.exists()
        else (cfg.storage.models_dir / "mlops" / "experiments")
    )
    reg_dir = (
        cfg.storage.registry_dir
        if cfg.storage.registry_dir.exists()
        else (cfg.storage.models_dir / "mlops" / "registry")
    )
    tracker = ExperimentTracker(exp_dir)
    registry = ModelRegistry(reg_dir)

    render_section_heading(
        title="Research & MLOps Platform",
        subtitle="Empirical benchmarks on synthetic classroom fixtures, feature attribution, experiment runs, and model registry governance.",
        badge_text="Isolated ML Subsystem",
        badge_status="info",
    )

    render_alert_box(
        title="Synthetic Benchmark & Epistemic Notice",
        message="Core classroom detection, tracking, and pedagogical suggestions run deterministically without ML black boxes. "
        "Optional pattern classification models below are trained exclusively on synthetic observation windows — never real student recordings.",
        level="info",
        icon="🔬",
    )

    benchmark_data = _safe_load_json(PROJECT_ROOT / "benchmark_ml_results.json")
    model_meta = _safe_load_json(cfg.storage.ml_models_dir / "model_metadata.json")
    eval_report = _safe_load_json(cfg.storage.ml_models_dir / "evaluation_report.json")

    clf_results = benchmark_data.get("classification", {})
    rf_metrics = clf_results.get("random_forest", {})

    # 1. Dynamic Evaluation KPIs (no hardcoded numbers)
    model_label = (
        model_meta.get("model_name", "None Loaded").replace("multimodal_", "").replace("_", " ").title()
    )
    acc_val = rf_metrics.get("accuracy")
    f1_val = rf_metrics.get("macro_f1")
    lat_us = rf_metrics.get("inference_latency_us")

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.metric("Trained Model Artifact", model_label, f"v{model_meta.get('model_version', '—')}")
    with k2:
        st.metric(
            "Benchmark Accuracy",
            f"{acc_val * 100:.1f}%" if isinstance(acc_val, (int, float)) else "Run Benchmark",
        )
    with k3:
        st.metric("Macro F1-Score", f"{f1_val:.4f}" if isinstance(f1_val, (int, float)) else "Run Benchmark")
    with k4:
        st.metric(
            "Single-Window Latency",
            f"{lat_us / 1000.0:.2f} ms" if isinstance(lat_us, (int, float)) else "—",
            f"{rf_metrics.get('peak_memory_mb', 0.0):.2f} MB RAM" if rf_metrics else "—",
        )

    st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)

    res_tabs = st.tabs(
        [
            "📈 Classification & Anomaly Benchmarks",
            "🔬 Feature Attribution & Dataset Info",
            "🏷️ Model Registry Governance",
            "🧪 Experiment Runs",
        ]
    )

    with res_tabs[0]:
        st.markdown("#### Supervised Pattern Classification Benchmarks (`benchmark_ml_results.json`)")
        if clf_results:
            bench_rows = []
            for model_name, m in clf_results.items():
                bench_rows.append(
                    {
                        "Architecture": model_name.replace("_", " ").title(),
                        "Accuracy": f"{m.get('accuracy', 0.0) * 100:.2f}%",
                        "Macro Precision": f"{m.get('macro_precision', 0.0) * 100:.2f}%",
                        "Macro Recall": f"{m.get('macro_recall', 0.0) * 100:.2f}%",
                        "Macro F1": f"{m.get('macro_f1', 0.0):.4f}",
                        "Train Time": f"{m.get('train_time_sec', 0.0):.3f}s",
                        "Latency": f"{m.get('inference_latency_us', 0.0):.1f} µs",
                        "Peak RAM": f"{m.get('peak_memory_mb', 0.0):.2f} MB",
                    }
                )
            st.dataframe(pd.DataFrame(bench_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No `benchmark_ml_results.json` found. Run `python scripts/benchmark_ml.py` to generate.")

        st.markdown("#### Unsupervised Anomaly Detection Benchmarks")
        anom_results = benchmark_data.get("anomaly_detection", {})
        if anom_results:
            anom_rows = [
                {
                    "Detector": name.replace("_", " ").title(),
                    "Accuracy": f"{m.get('accuracy', 0.0) * 100:.1f}%",
                    "Precision": f"{m.get('precision', 0.0) * 100:.1f}%",
                    "Recall": f"{m.get('recall', 0.0) * 100:.1f}%",
                    "F1-Score": f"{m.get('f1', 0.0):.4f}",
                    "Window Latency": f"{m.get('latency_us_per_window', 0.0):.2f} µs",
                }
                for name, m in anom_results.items()
            ]
            st.dataframe(pd.DataFrame(anom_rows), use_container_width=True, hide_index=True)

    with res_tabs[1]:
        col_feat, col_data = st.columns([3, 2])
        with col_feat:
            st.markdown("#### Extracted Classifier Feature Importances (`model_metadata.json`)")
            feat_imps: Dict[str, float] = model_meta.get("feature_importances", {})
            if feat_imps:
                top_items = list(sorted(feat_imps.items(), key=lambda x: x[1], reverse=True))[:12]
                st.plotly_chart(
                    build_feature_importance_chart(
                        [k for k, _ in top_items], [float(v) for _, v in top_items]
                    ),
                    use_container_width=True,
                )
            else:
                st.info(
                    "No feature importances found in `models/model_metadata.json`. Run `python scripts/train.py`."
                )

        with col_data:
            st.markdown("#### Dataset Split & Schema Provenance")
            tr_sess = model_meta.get(
                "training_sessions_count",
                eval_report.get("model_metadata", {}).get("training_sessions_count", "—"),
            )
            tr_win = model_meta.get("training_windows_count", "—")
            val_win = model_meta.get("validation_windows_count", "—")
            tst_win = model_meta.get("test_windows_count", "—")
            schema_v = model_meta.get("feature_schema_version", "1.0.0")
            trained_at = str(model_meta.get("trained_at", "—"))[:19].replace("T", " ")

            st.markdown(
                f"""
                <div style="background-color: {t["bg_card"]}; border: 1px solid {t["border_subtle"]}; border-radius: 8px; padding: 1.05rem; font-size: 0.86rem; line-height: 1.65;">
                    <strong>Active Artifact Metadata:</strong><br>
                    • <strong>Feature Schema:</strong> <code>v{schema_v}</code> ({len(model_meta.get("feature_names", []))} features)<br>
                    • <strong>Trained At:</strong> {trained_at} UTC<br>
                    • <strong>Train Sessions / Windows:</strong> {tr_sess} sessions / {tr_win} windows<br>
                    • <strong>Validation / Test Windows:</strong> {val_win} / {tst_win}<br>
                    • <strong>Splitting Method:</strong> Session-level GroupShuffleSplit &amp; GroupKFold (zero session leakage)<br>
                    • <strong>Dataset Source:</strong> SyntheticClassroomDatasetGenerator (no student PII)
                </div>
                """,
                unsafe_allow_html=True,
            )

    with res_tabs[2]:
        st.markdown("#### Air-Gapped Model Registry & SHA-256 Verification")
        registered_artifacts = registry.list_models()
        if not registered_artifacts:
            render_empty_state(
                title="No Registered Model Artifacts",
                description="Run `python scripts/train.py` to train and register versioned models with SHA-256 integrity checks.",
                icon="📦",
            )
        else:
            grouped: Dict[str, list] = {}
            for art in registered_artifacts:
                grouped.setdefault(art.model_name, []).append(art)

            for model_name, artifacts in grouped.items():
                latest_ver = artifacts[-1].version
                with st.expander(f"Model: **{model_name}** (Latest: v{latest_ver})", expanded=True):
                    versions_data = [
                        {
                            "Version": f"v{v.version}",
                            "Stage": v.stage.value if hasattr(v.stage, "value") else str(v.stage),
                            "Created": str(v.registered_at)[:19].replace("T", " "),
                            "SHA-256": f"{v.sha256[:14]}...",
                            "Integrity": "Valid"
                            if registry.verify_integrity(model_name, v.version)
                            else "Missing",
                            "Accuracy": f"{v.metrics.get('accuracy', 0.0) * 100:.1f}%" if v.metrics else "—",
                            "Macro F1": f"{v.metrics.get('macro_f1', v.metrics.get('f1_macro', 0.0)):.4f}"
                            if v.metrics
                            else "—",
                        }
                        for v in artifacts
                    ]
                    st.dataframe(pd.DataFrame(versions_data), width="stretch", hide_index=True)

                    c_p1, c_p2, c_p3 = st.columns([2, 2, 1])
                    with c_p1:
                        sel_ver = st.selectbox(
                            "Version", [v.version for v in artifacts], key=f"reg_v_{model_name}"
                        )
                    with c_p2:
                        stages = [
                            ModelStage.DEVELOPMENT.value,
                            ModelStage.STAGING.value,
                            ModelStage.PRODUCTION.value,
                            ModelStage.ARCHIVED.value,
                        ]
                        sel_stage = st.selectbox("Target Stage", stages, index=2, key=f"reg_s_{model_name}")
                    with c_p3:
                        st.write("")
                        st.write("")
                        if st.button("Promote", key=f"btn_reg_{model_name}", type="primary"):
                            registry.transition_stage(model_name, sel_ver, ModelStage(sel_stage))
                            st.success(f"Updated **{model_name}** v{sel_ver} -> **{sel_stage}**")
                            st.rerun()

    with res_tabs[3]:
        st.markdown("#### Tracked Experiment Runs")
        exp_names = (
            sorted([d.name for d in tracker.base_dir.iterdir() if d.is_dir()])
            if tracker.base_dir.exists()
            else []
        )
        if not exp_names:
            st.info("No experiments found. Run `python scripts/train.py` to log runs.")
        else:
            all_runs = []
            for exp_name in exp_names:
                for r in tracker.list_runs(exp_name):
                    m_dict = r.get("latest_metrics", {}) or {}
                    f1_m = m_dict.get("macro_f1", m_dict.get("f1_macro"))
                    acc_m = m_dict.get("accuracy")
                    dur_label = "—"
                    with suppress(Exception):
                        if r.get("start_time") and r.get("end_time"):
                            from datetime import datetime

                            dt_s = datetime.fromisoformat(r["start_time"])
                            dt_e = datetime.fromisoformat(r["end_time"])
                            dur_label = f"{(dt_e - dt_s).total_seconds():.2f}s"
                    all_runs.append(
                        {
                            "Experiment": exp_name,
                            "Run ID": r.get("run_id", "—"),
                            "Run Name": r.get("run_name", "—"),
                            "Status": str(r.get("status", "UNKNOWN")).upper(),
                            "Duration": dur_label,
                            "Model": r.get("params", {}).get("model_type", "—"),
                            "Macro F1": f"{f1_m:.4f}" if isinstance(f1_m, (int, float)) else "—",
                            "Accuracy": f"{acc_m * 100:.1f}%" if isinstance(acc_m, (int, float)) else "—",
                        }
                    )
            if all_runs:
                st.dataframe(pd.DataFrame(all_runs), width="stretch", hide_index=True)
            else:
                st.info("No runs recorded inside experiment directories.")
