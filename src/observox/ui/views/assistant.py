"""Workspace 5: AI Teaching Assistant View Controller (Deterministic Pedagogical Decision Support)."""

from __future__ import annotations

from typing import Optional
import streamlit as st

from observox.agent.recommendation_engine import TeachingRecommendationEngine
from observox.config.settings import AppConfig, get_config
from observox.core.schemas.fusion import WindowActivityScore
from observox.database.repository import DatabaseManager
from observox.ui.components.selectors import session_selector
from observox.ui.styles.design_system import (
    PRIORITY_THEMES,
    STATUS_COLORS,
    render_empty_state,
    render_section_heading,
)


def render_assistant_section(db: DatabaseManager, config: Optional[AppConfig] = None) -> None:
    """Render deterministic pedagogical recommendations with evidence attribution, limitations, and feedback."""
    cfg = config or get_config()

    render_section_heading(
        title="AI Teaching Assistant",
        subtitle="Deterministic, offline pedagogical decision support grounded in observable classroom activity windows.",
        badge_text="Rule-Based & Transparent",
        badge_status="info",
    )

    st.info(
        "ℹ️ **Advisory Decision Support Only** — Recommendations arise from deterministic heuristic rules over "
        "classroom aggregates. They NEVER grade individual students, execute disciplinary actions, or claim psychological comprehension."
    )

    sid = session_selector(
        db, label="Select Session for Pedagogical Recommendations:", key="sel_sess_assistant"
    )
    if not sid:
        return

    recommendations = db.get_recommendations(sid)

    # Priority breakdown KPIs
    urgent_cnt = sum(1 for r in recommendations if r.get("priority") == "Urgent")
    warning_cnt = sum(1 for r in recommendations if r.get("priority") == "Warning")
    medium_cnt = sum(1 for r in recommendations if r.get("priority") == "Medium")
    info_cnt = sum(1 for r in recommendations if r.get("priority") == "Info")

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        st.metric("Total Suggestions", len(recommendations))
    with k2:
        st.metric("Urgent Actions", urgent_cnt)
    with k3:
        st.metric("Warnings", warning_cnt)
    with k4:
        st.metric("Concept Checks", medium_cnt)
    with k5:
        st.metric("Discussion Cues", info_cnt)

    st.markdown("<div style='margin-top: 0.9rem;'></div>", unsafe_allow_html=True)

    # Filter & Context Re-evaluation Bar
    c_f1, c_f2, c_f3 = st.columns([2, 2, 1])
    with c_f1:
        prio_filter = st.selectbox(
            "Filter by Priority Level",
            options=["All", "Urgent", "Warning", "Medium", "Info"],
            key="asst_prio_filter",
        )
    with c_f2:
        context_mode = st.selectbox(
            "Classroom Pedagogy Context",
            options=["lecture", "interactive_seminar", "lab_workshop", "quiet_study_or_exam"],
            format_func=lambda s: s.replace("_", " ").title(),
            key="asst_context_mode",
        )
    with c_f3:
        st.write("")
        st.write("")
        if st.button("🔄 Re-evaluate Context", use_container_width=True, key="btn_reeval_assistant"):
            raw_fusion = db.get_fusion_scores(sid)
            if raw_fusion:
                win_objs = []
                for i, f in enumerate(raw_fusion):
                    vp = float(f.get("visual_presence", 0.0))
                    aa = float(f.get("audio_activity", 0.0))
                    mv = float(f.get("movement_level", 0.0))
                    score_v = float(f["activity_score"])
                    conf_v = float(f.get("confidence", 0.85))
                    mods = [m for m, val in (("visual", vp), ("audio", aa)) if val > 0.0] or [
                        "visual",
                        "audio",
                    ]
                    win_objs.append(
                        WindowActivityScore(
                            window_index=i + 1,
                            window_start=float(f["window_start"]),
                            window_end=float(f["window_end"]),
                            visual_presence=vp,
                            audio_activity=aa,
                            movement_level=mv,
                            activity_score=score_v,
                            confidence=conf_v,
                            label=str(f.get("label", "Moderate")),
                            modalities_present=mods,
                            visual_contribution=round(vp * 40.0, 2),
                            audio_contribution=round(aa * 40.0, 2),
                            movement_contribution=round(mv * 20.0, 2),
                            classroom_activity_index=score_v,
                            overall_signal_confidence=conf_v,
                            contributing_modalities=mods,
                        )
                    )
                engine = TeachingRecommendationEngine(config=cfg.agent, session_type=context_mode)
                new_recs = engine.evaluate_timeline(sid, win_objs)
                if new_recs:
                    db.record_recommendations_batch(sid, [r.to_dict() for r in new_recs])
                st.success(
                    f"Evaluated {len(win_objs)} windows under `{context_mode}` context -> {len(new_recs)} recommendations."
                )
                st.rerun()
            else:
                st.warning("No timeline windows available for this session to evaluate.")

    filtered_recs = [
        r for r in recommendations if prio_filter == "All" or r.get("priority", "Medium") == prio_filter
    ]

    if not filtered_recs:
        render_empty_state(
            title="No Recommendations Match Current Filter",
            description="No contextual heuristic rules were triggered under the selected priority filter or timeline thresholds.",
            icon="💡",
        )
        return

    st.markdown("#### Contextual Suggestion Cards")

    limitations_map = {
        "sustained_low_activity": "Sustained quietness may reflect attentive listening or note-taking rather than disengagement.",
        "increasing_noise": "Background HVAC, corridor sound, or device interference can elevate RMS energy independently of speech.",
        "reduced_visual_presence": "Lower detection counts often indicate camera occlusion, seating blind spots, or lighting glare — not absence.",
        "missing_modality": "Reduced confidence because one sensor stream was unavailable or silent during these intervals.",
        "prolonged_silence": "Extended quiet intervals are normal during individual reading or independent seatwork.",
        "high_interaction": "Simultaneous acoustic bursts and motion correlate with discussion or transitions.",
    }

    for rec in filtered_recs:
        prio = rec.get("priority", "Medium")
        theme = PRIORITY_THEMES.get(prio, STATUS_COLORS["neutral"])
        ts_val = rec.get("timestamp")
        ts_str = f"{ts_val:.1f}s" if isinstance(ts_val, (int, float)) else str(ts_val)
        rec_id = str(rec.get("id", f"rec-{ts_str}"))
        rule_src = str(rec.get("rule_source", "heuristic"))
        limitation_text = limitations_map.get(
            rule_src,
            "Heuristic observation derived solely from local audio/visual physical proxies; interpret using instructor judgment.",
        )

        supp = rec.get("supporting_metrics", {})
        evidence_bullets = rec.get("supporting_evidence") or []
        if not evidence_bullets and isinstance(supp, dict) and supp:
            evidence_bullets = [f"{k}: {v}" for k, v in supp.items()]

        ev_html = (
            "".join(f"<li>{item}</li>" for item in evidence_bullets)
            if evidence_bullets
            else "<li>Triggered by synchronized timeline threshold.</li>"
        )

        st.markdown(
            f"""
            <div style="border-left: 4px solid {theme["accent"]}; background-color: {theme["bg"]};
                        border-top: 1px solid {theme["border"]}; border-right: 1px solid {theme["border"]};
                        border-bottom: 1px solid {theme["border"]}; border-radius: 8px;
                        padding: 1rem 1.25rem; margin-bottom: 0.75rem;">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.45rem;">
                    <span style="font-weight: 700; font-size: 1.04rem; color: #0f172a;">
                        {rec["condition"]}
                    </span>
                    <div style="display: flex; gap: 6px; align-items: center;">
                        <span style="background-color: {theme["accent"]}; color: #ffffff; font-weight: 600;
                                     font-size: 0.72rem; padding: 2px 8px; border-radius: 4px;">
                            {prio.upper()}
                        </span>
                        <span style="background-color: #ffffff; color: #334155; border: 1px solid #cbd5e1;
                                     font-size: 0.74rem; padding: 2px 8px; border-radius: 4px;">
                            Quality Conf: {rec.get("confidence", "Medium")}
                        </span>
                        <span style="background-color: #f1f5f9; color: #475569; font-size: 0.74rem;
                                     padding: 2px 8px; border-radius: 4px; font-variant-numeric: tabular-nums;">
                            ⏱ {ts_str}
                        </span>
                    </div>
                </div>
                <div style="font-size: 0.88rem; color: #334155; margin-bottom: 0.4rem;">
                    <strong>Explanation:</strong> {rec["explanation"]}
                </div>
                <div style="font-size: 0.85rem; color: #334155; margin-bottom: 0.45rem;">
                    <strong>Supporting Observable Evidence:</strong>
                    <ul style="margin: 0.25rem 0 0 1.1rem; padding: 0;">{ev_html}</ul>
                </div>
                <div style="font-size: 0.9rem; font-weight: 600; color: #0f172a; margin-bottom: 0.4rem;">
                    💡 <strong>Suggested Teaching Action:</strong> {rec["suggestion"]}
                </div>
                <div style="font-size: 0.78rem; color: #475569; border-top: 1px solid rgba(148,163,184,0.3); padding-top: 0.35rem;">
                    <strong>Rule:</strong> <code>{rule_src}</code> | <strong>Applicable Limitation:</strong> {limitation_text}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        fb1, fb2, fb3 = st.columns([1, 1, 4])
        with fb1:
            if st.button("👍 Useful", key=f"btn_asst_up_{rec_id}"):
                db.record_feedback(
                    session_id=sid,
                    action="mark_useful",
                    recommendation_id=rec_id,
                    rating=5,
                    rule_name=rule_src,
                )
                st.success("Recorded useful feedback.")
        with fb2:
            if st.button("👎 Dismiss", key=f"btn_asst_down_{rec_id}"):
                db.record_feedback(
                    session_id=sid,
                    action="dismiss",
                    recommendation_id=rec_id,
                    rating=2,
                    rule_name=rule_src,
                )
                st.info("Recorded feedback.")
        with fb3:
            with st.expander(f"Inspect Raw Telemetry Metrics ({rec_id})"):
                st.json(supp if isinstance(supp, dict) else {})
