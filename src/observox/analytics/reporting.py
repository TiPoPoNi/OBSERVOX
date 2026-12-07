"""Session reporting, CSV/JSON exports, and printable HTML/PDF report generator."""

from __future__ import annotations

import csv
import html
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from observox.analytics.session_analytics import generate_session_summary
from observox.config.logging_config import get_logger
from observox.core.schemas.attendance import AttendanceStatus
from observox.core.schemas.session import SessionStatus
from observox.database.connection import get_current_iso_timestamp
from observox.database.repository import DatabaseManager

logger = get_logger("observox.analytics.reporting")


def export_timeline_csv(db: DatabaseManager, session_id: str, output_path: Path | str) -> Path:
    """Export window-by-window multimodal activity timeline scores to CSV.

    Args:
        db: DatabaseManager instance.
        session_id: Session identifier.
        output_path: Target CSV file path.

    Returns:
        Path: Resolved Path to written CSV file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fusion_scores = db.get_fusion_scores(session_id)

    fieldnames = [
        "window_start",
        "window_end",
        "visual_presence",
        "audio_activity",
        "movement_level",
        "activity_score",
        "confidence",
        "label",
    ]

    with open(path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for score in fusion_scores:
            writer.writerow(score)

    logger.info("Exported %d timeline windows to '%s'", len(fusion_scores), path)
    return path


def export_attendance_csv(db: DatabaseManager, session_id: str, output_path: Path | str) -> Path:
    """Export participant attendance roster records to CSV.

    Args:
        db: DatabaseManager instance.
        session_id: Session identifier.
        output_path: Target CSV file path.

    Returns:
        Path: Resolved Path.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    records = db.get_attendance_records(session_id)

    fieldnames = [
        "track_id",
        "roster_name",
        "student_id",
        "status",
        "presence_duration_seconds",
        "presence_percentage",
        "detection_intervals",
        "notes",
    ]

    with open(path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for rec in records:
            writer.writerow(rec)

    logger.info("Exported %d attendance records to '%s'", len(records), path)
    return path


def export_session_json(db: DatabaseManager, session_id: str, output_path: Path | str) -> Path:
    """Export complete structured session summary to JSON.

    Args:
        db: DatabaseManager instance.
        session_id: Session identifier.
        output_path: Target JSON file path.

    Returns:
        Path: Resolved Path.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    summary = generate_session_summary(db, session_id)

    with open(path, mode="w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    logger.info("Exported session JSON to '%s'", path)
    return path


def generate_html_report(summary: Dict[str, Any]) -> str:
    """Generate a responsive, print-ready HTML/PDF observation report.

    Formatted with CSS @media print styles for direct Save as PDF in any browser.

    Args:
        summary: Session summary dictionary from generate_session_summary.

    Returns:
        str: Self-contained HTML report string.
    """
    session_id = html.escape(str(summary.get("session_id", "Unknown")))
    title = html.escape(str(summary.get("title", "Classroom Observation Report")))
    duration_min = summary.get("duration_minutes", 0.0)
    start_time = html.escape(str(summary.get("start_time", "—")))
    session_type = html.escape(str(summary.get("session_type", "lecture")).replace("_", " ").title())
    generated_at = html.escape(str(summary.get("report_generated_at", get_current_iso_timestamp())))

    att = summary.get("attendance", {})
    act = summary.get("activity", {})
    recs = summary.get("recommendations", {}).get("items", [])

    # Attendance table rows
    att_rows = ""
    for r in att.get("records", []):
        status_raw = str(r.get("status", "Unknown"))
        status_color = "#10b981" if "present" in status_raw.lower() else "#f59e0b"
        r_name = html.escape(str(r.get("roster_name") or "Unmapped Anonymous Track"))
        s_id = html.escape(str(r.get("student_id") or "—"))
        conf_txt = "Confirmed" if r.get("is_confirmed") else "Observed Only"
        att_rows += f"""
        <tr>
            <td>#P_{r.get('track_id', '?')}</td>
            <td><strong>{r_name}</strong> ({s_id})</td>
            <td><span style="color: {status_color}; font-weight: bold;">{html.escape(status_raw)}</span> <small>({conf_txt})</small></td>
            <td>{r.get('presence_percentage', 0.0):.1f}%</td>
            <td>{r.get('presence_duration_seconds', 0.0):.1f}s</td>
        </tr>
        """

    # Recommendation list items
    rec_items = ""
    for r in recs:
        prio = str(r.get("priority", "Medium"))
        prio_color = "#ef4444" if prio == "Urgent" else "#f59e0b" if prio == "Warning" else "#3b82f6"
        rec_items += f"""
        <div style="border-left: 4px solid {prio_color}; padding: 10px 14px; margin-bottom: 12px; background: #f8fafc; border-radius: 4px;">
            <div style="display: flex; justify-content: space-between; font-size: 0.85rem; color: #64748b; margin-bottom: 4px;">
                <span>Priority: <strong>{html.escape(prio)}</strong> | Rule: {html.escape(str(r.get('rule_source', '—')))}</span>
                <span>Time: {r.get('timestamp', 0.0):.1f}s</span>
            </div>
            <div style="font-weight: 600; color: #1e293b; margin-bottom: 4px;">{html.escape(str(r.get('condition', 'Observation')))}</div>
            <div style="font-size: 0.9rem; color: #475569; margin-bottom: 6px;">{html.escape(str(r.get('explanation', '')))}</div>
            <div style="font-size: 0.9rem; color: #0284c7;"><strong>Suggested Action:</strong> {html.escape(str(r.get('suggestion', '')))}</div>
        </div>
        """

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>OBSERVOX Report - {session_id}</title>
<style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; color: #1e293b; line-height: 1.5; margin: 0; padding: 24px; background: #ffffff; }}
    .header {{ border-bottom: 2px solid #e2e8f0; padding-bottom: 16px; margin-bottom: 24px; }}
    .title {{ font-size: 1.6rem; font-weight: 700; color: #0f172a; margin: 0 0 6px 0; }}
    .meta {{ font-size: 0.9rem; color: #64748b; }}
    .metrics-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 28px; }}
    .metric-card {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px; text-align: center; }}
    .metric-val {{ font-size: 1.8rem; font-weight: 700; color: #2563eb; margin-top: 4px; }}
    .metric-lbl {{ font-size: 0.8rem; text-transform: uppercase; color: #64748b; letter-spacing: 0.05em; }}
    h2 {{ font-size: 1.15rem; font-weight: 600; color: #0f172a; border-bottom: 1px solid #e2e8f0; padding-bottom: 6px; margin-top: 28px; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 0.9rem; }}
    th, td {{ padding: 10px 12px; text-align: left; border-bottom: 1px solid #e2e8f0; }}
    th {{ background: #f1f5f9; color: #475569; font-weight: 600; }}
    .disclaimer {{ margin-top: 36px; padding: 14px; background: #fffbeb; border: 1px solid #fef3c7; border-radius: 6px; font-size: 0.85rem; color: #92400e; }}
    @media print {{ body {{ padding: 0; }} .metric-card {{ border: 1px solid #cbd5e1; }} }}
</style>
</head>
<body>
    <div class="header">
        <h1 class="title">OBSERVOX Classroom Observation Report</h1>
        <div class="meta">
            Session: <strong>{title}</strong> ({session_id}) | Type: <strong>{session_type}</strong> | Started: <strong>{start_time}</strong> | Duration: <strong>{duration_min:.1f} mins</strong>
        </div>
    </div>

    <div class="metrics-grid">
        <div class="metric-card">
            <div class="metric-lbl">Total Attendance</div>
            <div class="metric-val">{att.get('present', 0)} / {att.get('total_participants', 0)}</div>
        </div>
        <div class="metric-card">
            <div class="metric-lbl">Avg Activity Score</div>
            <div class="metric-val">{act.get('mean_activity_score', 0.0):.1f}</div>
        </div>
        <div class="metric-card">
            <div class="metric-lbl">Visual Coverage</div>
            <div class="metric-val">{act.get('visual_observation_coverage_percentage', 0.0):.1f}%</div>
        </div>
        <div class="metric-card">
            <div class="metric-lbl">Signal Confidence</div>
            <div class="metric-val">{int(act.get('mean_signal_confidence', 1.0) * 100)}%</div>
        </div>
    </div>

    <h2>Attendance Roster Summary</h2>
    <table>
        <thead>
            <tr><th>Track</th><th>Attendee</th><th>Status</th><th>Presence %</th><th>Observed Time</th></tr>
        </thead>
        <tbody>
            {att_rows or '<tr><td colspan="5">No attendance records found.</td></tr>'}
        </tbody>
    </table>

    <h2>Pedagogical Decision Support</h2>
    <div>
        {rec_items or '<p style="color: #64748b; font-size: 0.9rem;">No alert thresholds triggered during this session.</p>'}
    </div>

    <div class="disclaimer">
        <strong>Epistemic Notice:</strong> {html.escape(str(summary.get('epistemic_disclaimer', 'Observable physical behavioral proxies only. Does not measure student cognition, attention, intelligence, or emotions.')))}<br>
        <small>Generated: {generated_at}</small>
    </div>
</body>
</html>"""
    return html_doc


def generate_synthetic_demo_session(
    db: DatabaseManager,
    title: str = "[DEMO] Multimodal AI & Classroom Dynamics",
) -> str:
    """Generate a fully realized, non-judgmental synthetic demo session in SQLite.

    Guaranteed never to overwrite real attendance records. All participant records
    and session entries are explicitly tagged is_demo=True and separated from private sessions.
    """
    demo_session_id = f"demo-session-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f')[:19]}"
    duration_seconds = 600.0  # 10 minutes

    # 1. Create session explicitly marked as synthetic demo
    db.create_session(
        session_id=demo_session_id,
        title=title,
        session_type="interactive_seminar",
        subject="Synthetic Classroom Demo",
        is_demo=True,
    )
    db.update_session_status(
        session_id=demo_session_id,
        status=SessionStatus.COMPLETED.value,
        end_time=get_current_iso_timestamp(),
        duration_seconds=duration_seconds,
    )

    # 2. Map synthetic roster participants
    synthetic_students = [
        (1, "Synthetic Student A (Alice)", "DEMO-001", "Row 1 Left (Synthetic Demo)"),
        (2, "Synthetic Student B (Bob)", "DEMO-002", "Row 1 Center (Synthetic Demo)"),
        (3, "Synthetic Student C (Charlie)", "DEMO-003", "Row 2 Right (Synthetic Demo)"),
        (4, "Synthetic Student D (Diana)", "DEMO-004", "Row 2 Left (Synthetic Demo)"),
        (5, "Synthetic Student E (Evan)", "DEMO-005", "Row 3 Center (Synthetic Demo)"),
    ]

    for track_id, name, stu_id, notes in synthetic_students:
        db.map_roster_participant(
            session_id=demo_session_id,
            track_id=track_id,
            roster_name=name,
            student_id=stu_id,
            notes=notes,
        )

    # 3. Insert realistic synthetic fusion timeline & acoustic metrics
    timeline_rows = []
    audio_rows = []
    for i in range(20):  # 20 windows of 5.0s = 100s
        w_start = i * 5.0
        w_end = w_start + 5.0
        vis = 0.85 if i < 15 else 0.40
        aud = 0.65 if (5 <= i <= 12) else 0.15
        mov = 0.35 if aud > 0.5 else 0.10
        score = (vis * 40.0) + (aud * 40.0) + (mov * 20.0)
        label = "High observed activity" if score >= 70 else "Moderate observed activity" if score >= 30 else "Low observed activity"

        timeline_rows.append({
            "window_start": w_start,
            "window_end": w_end,
            "visual_presence": vis,
            "audio_activity": aud,
            "movement_level": mov,
            "activity_score": score,
            "confidence": 0.92,
            "label": label,
        })
        audio_rows.append({
            "timestamp": w_end,
            "window_start": w_start,
            "window_end": w_end,
            "rms_energy": 0.048 if aud > 0.5 else 0.012,
            "zero_crossing_rate": 0.075 if aud > 0.5 else 0.032,
            "activity_detected": aud > 0.4,
            "noise_level": "moderate" if aud > 0.5 else "low",
        })
    db.record_fusion_scores_batch(demo_session_id, timeline_rows)
    db.record_audio_metrics_batch(demo_session_id, audio_rows)

    # 4. Insert realistic attendance (3 present, 1 insufficient, 1 pending)
    attendance_records = [
        (1, 95.0, 95.0, 19, AttendanceStatus.PRESENT.value),
        (2, 90.0, 90.0, 18, AttendanceStatus.PRESENT.value),
        (3, 80.0, 80.0, 16, AttendanceStatus.PRESENT.value),
        (4, 35.0, 35.0, 7, AttendanceStatus.INSUFFICIENT_PRESENCE.value),
        (5, 55.0, 55.0, 11, AttendanceStatus.PENDING_CONFIRMATION.value),
    ]
    for tid, dur, pct, cnt, status in attendance_records:
        db.record_attendance(
            session_id=demo_session_id,
            track_id=tid,
            status=status,
            first_seen=0.0,
            last_seen=dur,
            presence_duration_seconds=dur,
            presence_percentage=pct,
            detection_intervals=cnt,
        )

    # 5. Insert sample recommendations (3 recommendations)
    demo_recs = [
        {
            "id": f"rec-{demo_session_id}-01",
            "timestamp": 80.0,
            "priority": "Medium",
            "condition": "Sustained Low Classroom Activity",
            "explanation": "Observed activity remained below threshold.",
            "suggestion": "Introduce an interactive check.",
            "rule_source": "sustained_low_activity",
            "confidence": "Medium",
        },
        {
            "id": f"rec-{demo_session_id}-02",
            "timestamp": 250.0,
            "priority": "Info",
            "condition": "High Multimodal Interaction Interval",
            "explanation": "Concurrent elevation of acoustic activity and physical motion observed.",
            "suggestion": "Strong collaborative energy detected. Favorable interval for peer problem solving.",
            "rule_source": "high_interaction",
            "confidence": "High",
        },
        {
            "id": f"rec-{demo_session_id}-03",
            "timestamp": 510.0,
            "priority": "Warning",
            "condition": "Reduced Visual Participant Presence",
            "explanation": "Visual observation coverage dropped below threshold.",
            "suggestion": "Check camera positioning and coverage.",
            "rule_source": "reduced_visual_presence",
            "confidence": "Medium",
        },
    ]
    db.record_recommendations_batch(demo_session_id, demo_recs)

    logger.info("Generated synthetic demo session '%s'", demo_session_id)
    return demo_session_id
