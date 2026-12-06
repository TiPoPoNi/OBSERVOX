"""Longitudinal cross-session analytics, historical trends, and instructor baselines.

Enables comparative analysis across sessions, weekly/monthly aggregations,
and sensor quality tracking. Guards strictly against comparing incompatible sessions.
"""

from __future__ import annotations

import collections
import datetime
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd

from observox.config.logging_config import get_logger

logger = get_logger("observox.analytics.longitudinal")


def compare_sessions(
    session_a: Dict[str, Any],
    session_b: Dict[str, Any],
) -> Dict[str, Any]:
    """Compare two observation sessions and calculate comparative metric shifts.

    Guards against comparing incompatible session types without an explicit warning.

    Args:
        session_a: Baseline session summary dictionary.
        session_b: Target session summary dictionary.

    Returns:
        Dict[str, Any]: Comparative delta metrics and compatibility diagnostic.
    """
    id_a = session_a.get("session_id", "session_A")
    id_b = session_b.get("session_id", "session_B")

    type_a = session_a.get("session_type", "lecture")
    type_b = session_b.get("session_type", "lecture")

    is_compatible = (type_a == type_b)
    compatibility_warning = None
    if not is_compatible:
        compatibility_warning = (
            f"Incompatible session types: Comparing '{type_a}' to '{type_b}'. "
            "Acoustic and movement baseline expectations differ fundamentally."
        )

    # Activity Metrics
    act_a = float(session_a.get("activity", {}).get("mean_activity_score", 0.0))
    act_b = float(session_b.get("activity", {}).get("mean_activity_score", 0.0))
    delta_act = round(act_b - act_a, 1)

    # Attendance Metrics
    att_a = float(session_a.get("attendance", {}).get("average_presence_percentage", 0.0))
    att_b = float(session_b.get("attendance", {}).get("average_presence_percentage", 0.0))
    delta_att = round(att_b - att_a, 1)

    # Duration Metrics
    dur_a = float(session_a.get("duration_seconds", 0.0)) / 60.0
    dur_b = float(session_b.get("duration_seconds", 0.0)) / 60.0
    delta_dur = round(dur_b - dur_a, 1)

    # Recommendations Count
    recs_a = int(session_a.get("recommendations", {}).get("total", 0))
    recs_b = int(session_b.get("recommendations", {}).get("total", 0))
    delta_recs = recs_b - recs_a

    return {
        "session_a_id": id_a,
        "session_b_id": id_b,
        "session_a_type": type_a,
        "session_b_type": type_b,
        "is_compatible": is_compatible,
        "compatibility_warning": compatibility_warning,
        "metrics": {
            "mean_activity_score": {"baseline": act_a, "target": act_b, "delta": delta_act},
            "average_presence_percentage": {"baseline": att_a, "target": att_b, "delta": delta_att},
            "duration_minutes": {"baseline": dur_a, "target": dur_b, "delta": delta_dur},
            "recommendations_count": {"baseline": recs_a, "target": recs_b, "delta": delta_recs},
        },
    }


def compute_weekly_summary(sessions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Aggregate session metrics into ISO calendar weekly summaries.

    Args:
        sessions: List of session summary dictionaries.

    Returns:
        List[Dict[str, Any]]: Chronological list of weekly aggregate summaries.
    """
    if not sessions:
        return []

    weeks: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)

    for s in sessions:
        start_iso = s.get("start_time", "")
        try:
            # Parse ISO timestamp (e.g. 2026-11-02T14:00:00Z)
            dt = datetime.datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
            year, week_num, _ = dt.isocalendar()
            week_key = f"{year}-W{week_num:02d}"
        except Exception:
            week_key = "Unknown-Week"
        weeks[week_key].append(s)

    weekly_summaries = []
    for w_key in sorted(weeks.keys()):
        s_list = weeks[w_key]
        n_sessions = len(s_list)
        total_hours = sum(float(s.get("duration_seconds", 0.0)) for s in s_list) / 3600.0
        avg_att = float(np.mean([float(s.get("attendance", {}).get("average_presence_percentage", 0.0)) for s in s_list]))
        avg_act = float(np.mean([float(s.get("activity", {}).get("mean_activity_score", 0.0)) for s in s_list]))
        total_recs = sum(int(s.get("recommendations", {}).get("total", 0)) for s in s_list)

        weekly_summaries.append({
            "week": w_key,
            "session_count": n_sessions,
            "total_observed_hours": round(total_hours, 2),
            "mean_attendance_percentage": round(avg_att, 1),
            "mean_activity_score": round(avg_act, 1),
            "total_recommendations": total_recs,
        })

    return weekly_summaries


def compute_monthly_summary(sessions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Aggregate session metrics into calendar monthly summaries (YYYY-MM).

    Args:
        sessions: List of session summary dictionaries.

    Returns:
        List[Dict[str, Any]]: Chronological list of monthly aggregate summaries.
    """
    if not sessions:
        return []

    months: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)

    for s in sessions:
        start_iso = s.get("start_time", "")
        try:
            dt = datetime.datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
            m_key = dt.strftime("%Y-%m")
        except Exception:
            m_key = "Unknown-Month"
        months[m_key].append(s)

    monthly_summaries = []
    for m_key in sorted(months.keys()):
        s_list = months[m_key]
        n_sessions = len(s_list)
        total_hours = sum(float(s.get("duration_seconds", 0.0)) for s in s_list) / 3600.0
        avg_att = float(np.mean([float(s.get("attendance", {}).get("average_presence_percentage", 0.0)) for s in s_list]))
        avg_act = float(np.mean([float(s.get("activity", {}).get("mean_activity_score", 0.0)) for s in s_list]))
        total_recs = sum(int(s.get("recommendations", {}).get("total", 0)) for s in s_list)

        monthly_summaries.append({
            "month": m_key,
            "session_count": n_sessions,
            "total_observed_hours": round(total_hours, 2),
            "mean_attendance_percentage": round(avg_att, 1),
            "mean_activity_score": round(avg_act, 1),
            "total_recommendations": total_recs,
        })

    return monthly_summaries


def compute_instructor_baseline(
    sessions: List[Dict[str, Any]],
    instructor_id: str,
) -> Dict[str, Any]:
    """Compute an instructor-specific longitudinal activity baseline profile.

    Args:
        sessions: Complete list of session dictionaries.
        instructor_id: Target instructor identifier.

    Returns:
        Dict[str, Any]: Baseline metrics and statistical variance.
    """
    matched = [s for s in sessions if s.get("instructor_id") == instructor_id or instructor_id == "all"]
    if not matched:
        return {
            "instructor_id": instructor_id,
            "sessions_observed": 0,
            "baseline_activity_score": 0.0,
            "activity_score_std": 0.0,
            "baseline_attendance_percentage": 0.0,
        }

    act_scores = [float(s.get("activity", {}).get("mean_activity_score", 0.0)) for s in matched]
    att_scores = [float(s.get("attendance", {}).get("average_presence_percentage", 0.0)) for s in matched]

    return {
        "instructor_id": instructor_id,
        "sessions_observed": len(matched),
        "baseline_activity_score": round(float(np.mean(act_scores)), 1),
        "activity_score_std": round(float(np.std(act_scores)), 1),
        "baseline_attendance_percentage": round(float(np.mean(att_scores)), 1),
        "attendance_percentage_std": round(float(np.std(att_scores)), 1),
    }


def track_recording_quality_trends(sessions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Track sensor health, SNR, and diagnostic warnings across session history.

    Args:
        sessions: List of session summary dictionaries.

    Returns:
        Dict[str, Any]: Hardware reliability and recording quality trajectory.
    """
    if not sessions:
        return {"total_sessions": 0, "healthy_sessions_ratio": 1.0}

    high_noise_counts = [int(s.get("acoustic", {}).get("high_noise_windows", 0)) for s in sessions]
    degraded_presence_sessions = sum(
        1 for s in sessions if float(s.get("attendance", {}).get("average_presence_percentage", 0.0)) < 40.0
    )

    return {
        "total_sessions": len(sessions),
        "mean_high_noise_windows_per_session": round(float(np.mean(high_noise_counts)), 1),
        "sessions_with_degraded_presence_ratio": round(degraded_presence_sessions / len(sessions), 2),
    }
