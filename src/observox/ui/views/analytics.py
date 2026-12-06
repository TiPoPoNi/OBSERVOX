"""Workspace 4: Intelligence & Multimodal Analytics View Controller."""

from __future__ import annotations

import io
from typing import Any, Dict, List, Optional
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from observox.config.settings import AppConfig, get_config
from observox.database.repository import DatabaseManager
from observox.ui.components.charts import (
    build_activity_timeline_chart,
    build_constituent_contributions_chart,
    build_modality_signals_chart,
)
from observox.ui.components.selectors import session_selector
from observox.ui.styles.design_system import (
    COLOR_BORDER_SUBTLE,
    COLOR_PRIMARY,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_PRIMARY,
    PRIORITY_THEMES,
    STATUS_COLORS,
    render_alert_box,
    render_empty_state,
    render_section_heading,
    render_status_badge,
)


def render_engagement_analytics(db: DatabaseManager, config: Optional[AppConfig] = None) -> None:
    """Render multimodal activity trajectories, constituent score points, and pedagogical advice."""
    cfg = config or get_config()

    render_section_heading(
        title="Classroom Intelligence Workspace",
        subtitle="Transparent multimodal feature fusion, observable physical activity timelines, and evidence-grounded pedagogical recommendations.",
        badge_text="Epistemic Integrity",
        badge_status="info",
    )

    sid = session_selector(db, label="Choose Session to Inspect Classroom Intelligence:", key="sel_sess_analytics")
    if not sid:
        return

    fusion_scores = db.get_fusion_scores(sid)
    recommendations = db.get_recommendations(sid)

    # 1. Epistemic Integrity Notice
    st.info(
        "🔬 **Observable Physical Activity Proxy** — The activity score (0–100) measures observable synchronized spatial motion, "
        "visual presence coverage, and acoustic speech energy. It does not measure internal cognitive attention, mental effort, or emotional state."
    )

    if not fusion_scores:
        render_empty_state(
            title="No Multimodal Metrics Available",
            description=f"Session `{sid}` does not have recorded multimodal telemetry yet. "
                        f"Run a live observation or load a synthetic classroom demo to generate intelligence analytics.",
            icon="🧠",
        )
        return

    # 2. Executive Analytics Metrics
    act_scores = [f["activity_score"] for f in fusion_scores]
    mean_score = sum(act_scores) / len(act_scores) if act_scores else 0.0
    mean_conf = sum(f.get("confidence", 0.8) for f in fusion_scores) / len(fusion_scores) if fusion_scores else 0.0

    # Historical baseline comparison
    all_sessions = db.list_sessions(limit=50)
    all_past_scores = []
    for s in all_sessions:
        if s["id"] != sid:
            past_fusions = db.get_fusion_scores(s["id"])
            all_past_scores.extend([p["activity_score"] for p in past_fusions])
    historical_avg = (sum(all_past_scores) / len(all_past_scores)) if all_past_scores else mean_score
    score_delta = mean_score - historical_avg

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.metric(
            label="Mean Activity Index",
            value=f"{mean_score:.1f} / 100",
            delta=f"{score_delta:+.1f} vs. Historical Avg" if all_past_scores else "Baseline",
        )
    with k2:
        zone_label = "High Activity" if mean_score >= 70 else ("Moderate Activity" if mean_score >= 30 else "Low Activity")
        zone_color = "normal" if mean_score >= 30 else "inverse"
        st.metric(label="Activity Zone", value=zone_label, delta="Physical proxy", delta_color=zone_color)
    with k3:
        st.metric(label="Mean Signal Confidence", value=f"{int(mean_conf * 100)}%", delta="Fused multi-sensor")
    with k4:
        st.metric(label="Analysis Windows", value=len(fusion_scores), delta="5.0s resolution")

    st.markdown("<div style='margin-top: 1.2rem;'></div>", unsafe_allow_html=True)

    # 3. Two Subtabs: Multimodal Analysis vs Pedagogical Recommendations
    subtab_signals, subtab_recs = st.tabs(["📊 Multimodal Trajectories & Attribution", "💡 Evidence-Backed Recommendations"])

    with subtab_signals:
        times = [f["window_end"] for f in fusion_scores]
        scores = [f["activity_score"] for f in fusion_scores]
        vis_vals = [f.get("visual_presence", f.get("visual_weight", 0.0)) * 100 for f in fusion_scores]
        aud_vals = [f.get("audio_activity", 0.0) * 100 for f in fusion_scores]
        mov_vals = [f.get("movement_level", 0.0) * 100 for f in fusion_scores]

        # Primary Activity Timeline
        fig_timeline = build_activity_timeline_chart(times, scores)
        st.plotly_chart(fig_timeline, use_container_width=True)

        # Modality Trajectories and Attribution
        col_c1, col_c2 = st.columns(2)

        with col_c1:
            fig_signals = build_modality_signals_chart(times, vis_vals, aud_vals, mov_vals)
            st.plotly_chart(fig_signals, use_container_width=True)

        with col_c2:
            w_v = cfg.fusion.weight_visual_presence
            w_a = cfg.fusion.weight_audio_activity
            w_m = cfg.fusion.weight_movement

            c_vis = [v * w_v for v in vis_vals]
            c_aud = [a * w_a for a in aud_vals]
            c_mov = [m * w_m for m in mov_vals]

            fig_bar = build_constituent_contributions_chart(times, c_vis, c_aud, c_mov)
            st.plotly_chart(fig_bar, use_container_width=True)

        # Telemetry Ledger
        st.markdown("##### Synchronized Window Telemetry Ledger")
        df_timeline = pd.DataFrame(
            [
                {
                    "Window End": f"{f['window_end']:.1f} s",
                    "Visual Presence": f"{f.get('visual_presence', f.get('visual_weight', 0.0)) * 100:.1f}%",
                    "Audio Activity": f"{f.get('audio_activity', 0.0) * 100:.1f}%",
                    "Movement Level": f"{f.get('movement_level', 0.0) * 100:.1f}%",
                    "Activity Score": f"{f['activity_score']:.1f}",
                    "Confidence": f"{int(f.get('confidence', 0.8) * 100)}%",
                    "Target Pattern": f.get("label", "Active Discussion"),
                }
                for f in fusion_scores
            ]
        )
        st.dataframe(df_timeline, use_container_width=True, hide_index=True)

        csv_buf = io.StringIO()
        df_timeline.to_csv(csv_buf, index=False)
        st.download_button(
            label="📥 Download Synchronized Timeline CSV",
            data=csv_buf.getvalue(),
            file_name=f"timeline_{sid}.csv",
            mime="text/csv",
        )

    with subtab_recs:
        st.markdown("#### Contextual Pedagogical Recommendations")
        st.caption("Evidence-grounded instructional suggestions generated by deterministic rules based on synchronized acoustic and visual trends.")

        if not recommendations:
            render_empty_state(
                title="No Recommendations Triggered",
                description="Classroom activity metrics did not violate any heuristic thresholds for high noise, prolonged silence, or visual occlusion.",
                icon="💡",
            )
        else:
            for rec in recommendations:
                p = rec.get("priority", "Medium")
                theme = PRIORITY_THEMES.get(p, STATUS_COLORS["neutral"])
                ts_val = rec.get("timestamp")
                ts_str = f"{ts_val:.1f}s" if isinstance(ts_val, (int, float)) else str(ts_val)
                rec_id = rec.get("id", f"rec-{int(ts_val or 0)}")

                st.markdown(
                    f"""
                    <div style="border-left: 4px solid {theme['accent']}; background-color: {theme['bg']};
                                border-top: 1px solid {theme['border']}; border-right: 1px solid {theme['border']};
                                border-bottom: 1px solid {theme['border']}; border-radius: 8px;
                                padding: 1.1rem 1.25rem; margin-bottom: 0.9rem;">
                        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.4rem;">
                            <span style="font-weight: 700; font-size: 1.05rem; color: #0f172a;">
                                {rec['condition']}
                            </span>
                            <div style="display: flex; gap: 6px; align-items: center;">
                                <span style="background-color: {theme['accent']}; color: #ffffff; font-weight: 600;
                                             font-size: 0.72rem; padding: 2px 8px; border-radius: 4px;">
                                    {p.upper()}
                                </span>
                                <span style="background-color: #f1f5f9; color: #475569; font-size: 0.75rem;
                                             padding: 2px 8px; border-radius: 4px; font-variant-numeric: tabular-nums;">
                                    ⏱ {ts_str}
                                </span>
                            </div>
                        </div>
                        <div style="font-size: 0.88rem; color: #334155; margin-bottom: 0.4rem;">
                            <strong>Observation:</strong> {rec['explanation']}
                        </div>
                        <div style="font-size: 0.9rem; font-weight: 600; color: #0f172a; margin-bottom: 0.4rem;">
                            💡 <strong>Suggested Teaching Action:</strong> {rec['suggestion']}
                        </div>
                        <div style="font-size: 0.78rem; color: #64748b;">
                            Rule Source: <code>{rec.get('rule_source', 'heuristic')}</code> | Signal Confidence: <strong>{rec.get('confidence', 'Medium')}</strong>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                # Teacher Feedback Interaction
                fb_c1, fb_c2, fb_c3 = st.columns([1, 1, 4])
                with fb_c1:
                    if st.button("👍 Helpful", key=f"btn_help_{rec_id}_{sid}"):
                        db.record_feedback(
                            session_id=sid,
                            action="accepted",
                            recommendation_id=str(rec_id),
                            rating=5,
                            rule_name=rec.get("rule_source"),
                        )
                        st.success("Feedback recorded! Thank you.")
                with fb_c2:
                    if st.button("👎 Not Relevant", key=f"btn_unhelp_{rec_id}_{sid}"):
                        db.record_feedback(
                            session_id=sid,
                            action="rejected",
                            recommendation_id=str(rec_id),
                            rating=1,
                            rule_name=rec.get("rule_source"),
                        )
                        st.info("Feedback recorded.")
                with fb_c3:
                    with st.expander(f"View Supporting Metrics ({rec_id})"):
                        st.json(rec.get("supporting_metrics", {}))


render_analytics_section = render_engagement_analytics
