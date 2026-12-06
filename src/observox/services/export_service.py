"""Export service for session summaries, attendance ledgers, multimodal timelines, and HTML/PDF reports."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any, Dict

import pandas as pd

from observox.analytics.reporting import (
    export_attendance_csv,
    export_session_json,
    export_timeline_csv,
    generate_html_report,
)
from observox.analytics.session_analytics import generate_session_summary
from observox.database.repository import DatabaseManager


class ExportService:
    """Handles structured data exports for classroom observation sessions."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def generate_full_session_csv(self, session_id: str) -> str:
        """Generate a complete multi-section CSV report text encompassing attendance, activity, and advice.

        Args:
            session_id: Session identifier.

        Returns:
            str: Full CSV string representation.
        """
        summary = generate_session_summary(self.db, session_id)
        if "error" in summary:
            return f"Error: {summary['error']}"

        buf = io.StringIO()
        writer = csv.writer(buf)

        # 1. Header Metadata
        writer.writerow(["=== OBSERVOX COMPLETE CLASSROOM OBSERVATION REPORT ==="])
        writer.writerow(["Session ID", summary["session_id"]])
        writer.writerow(["Title", summary["title"]])
        writer.writerow(["Status", summary["status"].upper()])
        writer.writerow(["Session Type", summary.get("session_type", "lecture")])
        writer.writerow(["Instructor ID", summary.get("instructor_id", "default_instructor")])
        writer.writerow(["Start Time", summary["start_time"]])
        writer.writerow(["End Time", summary.get("end_time") or "—"])
        writer.writerow(["Duration (seconds)", summary.get("duration_seconds", 0.0)])
        writer.writerow([])

        # 2. Executive Summary Metrics
        writer.writerow(["=== EXECUTIVE SUMMARY METRICS ==="])
        att = summary["attendance"]
        act = summary["activity"]
        recs = summary["recommendations"]
        writer.writerow(["Total Attendees", att["total_participants"]])
        writer.writerow(["Present Count", att["present"]])
        writer.writerow(["Insufficient Presence", att["insufficient"]])
        writer.writerow(["Pending Review", att["pending"]])
        writer.writerow(["Average Presence %", att["average_presence_percentage"]])
        writer.writerow(["Mean Activity Score (0-100)", act["mean_activity_score"]])
        writer.writerow(["Visual Observation Coverage %", act.get("visual_observation_coverage_percentage", 0.0)])
        writer.writerow(["Mean Modality Agreement", act.get("mean_modality_agreement", 1.0)])
        writer.writerow(["Signal Confidence", act.get("mean_signal_confidence", 1.0)])
        writer.writerow(["Teaching Recommendations Count", recs["total"]])
        writer.writerow([])

        # 3. Attendance Records Table
        writer.writerow(["=== ATTENDANCE RECORDS ==="])
        if att["records"]:
            df_att = pd.DataFrame(att["records"])
            cols = [c for c in ["track_id", "roster_name", "student_id", "status", "presence_duration_seconds", "presence_percentage", "detection_intervals", "notes"] if c in df_att.columns]
            df_att[cols].to_csv(buf, index=False)
        else:
            writer.writerow(["No attendance records recorded."])
        writer.writerow([])

        # 4. Activity Timeline Table
        writer.writerow(["=== MULTIMODAL ACTIVITY TIMELINE ==="])
        if act["timeline"]:
            df_timeline = pd.DataFrame(act["timeline"])
            cols = [c for c in ["window_start", "window_end", "visual_presence", "audio_activity", "movement_level", "activity_score", "confidence", "label"] if c in df_timeline.columns]
            df_timeline[cols].to_csv(buf, index=False)
        else:
            writer.writerow(["No activity timeline windows recorded."])
        writer.writerow([])

        # 5. Teaching Recommendations Table
        writer.writerow(["=== PEDAGOGICAL RECOMMENDATIONS RECORD ==="])
        if recs["items"]:
            df_recs = pd.DataFrame(recs["items"])
            cols = [c for c in ["timestamp", "priority", "condition", "explanation", "suggestion", "rule_source", "confidence"] if c in df_recs.columns]
            df_recs[cols].to_csv(buf, index=False)
        else:
            writer.writerow(["No recommendations recorded."])

        return buf.getvalue()

    def generate_html_report(self, session_id: str) -> str:
        """Generate a complete printable HTML/PDF report for a session."""
        summary = generate_session_summary(self.db, session_id)
        if "error" in summary:
            return f"<html><body><h1>Error: {summary['error']}</h1></body></html>"
        return generate_html_report(summary)

    def generate_session_json(self, session_id: str) -> str:
        """Generate a structured JSON export string for a session."""
        summary = generate_session_summary(self.db, session_id)
        return json.dumps(summary, indent=2)

    def export_timeline_csv(self, session_id: str, output_path: Path | str) -> Path:
        """Export timeline CSV to file."""
        return export_timeline_csv(self.db, session_id, output_path)

    def export_attendance_csv(self, session_id: str, output_path: Path | str) -> Path:
        """Export attendance CSV to file."""
        return export_attendance_csv(self.db, session_id, output_path)
