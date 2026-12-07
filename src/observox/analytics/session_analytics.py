"""Session analytics compilation, technical quality diagnostics, and multimodal aggregates."""

from __future__ import annotations

from typing import Any, Dict, List
import numpy as np

from observox.core.schemas.attendance import AttendanceStatus
from observox.database.repository import DatabaseManager


def generate_session_summary(db: DatabaseManager, session_id: str) -> Dict[str, Any]:
    """Compile comprehensive analytical summary of a completed or active classroom session.

    Args:
        db: Initialized DatabaseManager instance.
        session_id: Session identifier.

    Returns:
        Dict[str, Any]: Structured summary dictionary with attendance, timeline, and suggestions.
    """
    session = db.get_session(session_id)
    if not session:
        return {"error": f"Session '{session_id}' not found."}

    attendance_records = db.get_attendance_records(session_id)
    fusion_scores = db.get_fusion_scores(session_id)
    recommendations = db.get_recommendations(session_id)
    audio_metrics = db.get_audio_metrics(session_id)

    # 1. Attendance Aggregates
    total_participants = len(attendance_records)
    present_count = sum(1 for r in attendance_records if r["status"] == AttendanceStatus.PRESENT.value)
    insufficient_count = sum(
        1 for r in attendance_records if r["status"] == AttendanceStatus.INSUFFICIENT_PRESENCE.value
    )
    pending_count = sum(
        1 for r in attendance_records if r["status"] == AttendanceStatus.PENDING_CONFIRMATION.value
    )
    not_detected_count = sum(
        1 for r in attendance_records if r["status"] == AttendanceStatus.NOT_DETECTED.value
    )
    avg_presence = (
        sum(float(r.get("presence_percentage", 0.0)) for r in attendance_records) / total_participants
        if total_participants > 0
        else 0.0
    )

    # 2. Activity Timeline Aggregates
    activity_scores = [float(f.get("activity_score", 0.0)) for f in fusion_scores]
    confidences = [float(f.get("confidence", 1.0)) for f in fusion_scores]
    mean_activity = float(np.mean(activity_scores)) if activity_scores else 0.0
    max_activity = float(np.max(activity_scores)) if activity_scores else 0.0
    min_activity = float(np.min(activity_scores)) if activity_scores else 0.0
    mean_conf = float(np.mean(confidences)) if confidences else 1.0

    # Visual Observation Coverage: percentage of windows with visual presence > 0.0
    vis_presences = [float(f.get("visual_presence", 0.0)) for f in fusion_scores]
    vis_coverage = (
        float(np.mean([1.0 if v > 0.0 else 0.0 for v in vis_presences])) * 100.0
        if vis_presences
        else 0.0
    )

    # Modality agreement across windows
    aud_activities = [float(f.get("audio_activity", 0.0)) for f in fusion_scores]
    agreements = [
        1.0 - abs(v - a) for v, a in zip(vis_presences, aud_activities)
    ]
    mean_agreement = float(np.mean(agreements)) if agreements else 1.0

    # 3. Acoustic & Technical Quality Aggregates
    high_noise_windows = sum(1 for a in audio_metrics if a.get("noise_level") == "high")
    rms_list = [float(a.get("rms_energy", 0.0)) for a in audio_metrics]
    mean_rms = float(np.mean(rms_list)) if rms_list else 0.0

    # 4. Recommendation Aggregates
    recs_by_priority: Dict[str, int] = {}
    for r in recommendations:
        p = r.get("priority", "Medium")
        recs_by_priority[p] = recs_by_priority.get(p, 0) + 1

    duration = session.get("duration_seconds")
    duration_val = float(duration) if duration is not None else 0.0

    from observox.database.connection import get_current_iso_timestamp

    def _is_present(st_val: Any) -> bool:
        norm = str(st_val or "").strip().lower().replace(" ", "_")
        return norm in ("present", "confirmed_present", "present_confirmed")

    confirmed_count = sum(1 for r in attendance_records if r.get("is_confirmed"))
    present_count_ci = sum(1 for r in attendance_records if _is_present(r.get("status")))

    return {
        "session_id": session_id,
        "title": session["title"],
        "subject": session.get("subject", "General"),
        "is_demo": bool(session.get("is_demo", False)),
        "status": session["status"],
        "session_type": session.get("session_type", "lecture"),
        "instructor_id": session.get("instructor_id", "default_instructor"),
        "start_time": session["start_time"],
        "end_time": session.get("end_time"),
        "report_generated_at": get_current_iso_timestamp(),
        "duration_seconds": duration_val,
        "duration_minutes": round(duration_val / 60.0, 1),
        "attendance": {
            "total_participants": total_participants,
            "present": present_count_ci or present_count,
            "confirmed": confirmed_count,
            "insufficient": insufficient_count,
            "pending": pending_count,
            "not_detected": not_detected_count,
            "average_presence_percentage": round(avg_presence, 1),
            "records": attendance_records,
        },
        "activity": {
            "total_windows": len(fusion_scores),
            "mean_activity_score": round(mean_activity, 1),
            "max_activity_score": round(max_activity, 1),
            "min_activity_score": round(min_activity, 1),
            "mean_signal_confidence": round(mean_conf, 2),
            "visual_observation_coverage_percentage": round(vis_coverage, 1),
            "mean_modality_agreement": round(mean_agreement, 3),
            "timeline": fusion_scores,
        },
        "acoustic": {
            "total_audio_windows": len(audio_metrics),
            "high_noise_windows": high_noise_windows,
            "mean_rms_energy": round(mean_rms, 4),
        },
        "technical_quality": {
            "high_noise_incidents": high_noise_windows,
            "sensor_confidence": round(mean_conf, 2),
            "visual_coverage_percentage": round(vis_coverage, 1),
        },
        "recommendations": {
            "total": len(recommendations),
            "by_priority": recs_by_priority,
            "items": recommendations,
        },
        "epistemic_disclaimer": (
            "Observable physical behavioral metrics only. "
            "Does NOT infer or measure student attention, intelligence, internal cognitive states, or emotions."
        ),
    }
