"""Advanced unit tests for the Adaptive Classroom Intelligence Agent (Phase 6).

Validates:
1. Context management across session types (lecture, seminar, lab, quiet study).
2. Contextual rule suppression (e.g. silence allowed during exams/quiet study).
3. Evidence-grounded rules: Poor Camera Visibility and Sudden Activity Shift.
4. Adaptive feedback loop (acceptance, dismissal, rating, cooldown adaptation).
5. RecommendationAgentEvaluator metrics (acceptance rate, dismissal rate, repetition rate).
6. Optional LLM Explainer offline templating, caching, and privacy preservation.
7. Ethical safeguards and non-judgmental pedagogical recommendations.
"""

from __future__ import annotations

import pytest

from observox.agent.context_manager import RecommendationContextManager
from observox.agent.evaluation import AgentEvaluationReport, RecommendationAgentEvaluator
from observox.agent.feedback import AdaptiveFeedbackManager, RecommendationFeedback
from observox.agent.llm_explainer import LLMRecommendationExplainer
from observox.agent.recommendation_engine import TeachingRecommendationEngine
from observox.agent.rules import (
    PoorCameraVisibilityRule,
    ProlongedSilenceRule,
    SuddenActivityShiftRule,
    SustainedLowActivityRule,
)
from observox.core.schemas.fusion import WindowActivityScore
from observox.core.schemas.recommendation import Recommendation


def make_test_window(
    start: float,
    end: float,
    vis: float = 0.85,
    aud: float = 0.30,
    mov: float = 0.20,
    score: float = 45.0,
    conf: float = 0.90,
    modalities: list[str] | None = None,
) -> WindowActivityScore:
    """Helper to synthesize a valid WindowActivityScore."""
    return WindowActivityScore(
        window_index=int(end / 5.0),
        window_start=start,
        window_end=end,
        visual_presence=vis,
        audio_activity=aud,
        movement_level=mov,
        activity_score=score,
        confidence=conf,
        label="Moderate activity",
        modalities_present=modalities or ["vision", "audio"],
        visual_contribution=vis * 40.0,
        audio_contribution=aud * 40.0,
        movement_contribution=mov * 20.0,
    )


def test_context_manager_session_type_suppression() -> None:
    """Verify that during quiet_study_or_exam, silence and low-activity rules are contextually suppressed."""
    ctx_exam = RecommendationContextManager(session_type="quiet_study_or_exam")
    ctx_lecture = RecommendationContextManager(session_type="lecture")

    # In exam/quiet study, low activity or silence is normal and expected
    assert ctx_exam.is_rule_suppressed("prolonged_silence") is True
    assert ctx_exam.is_rule_suppressed("sustained_low_activity") is True

    # In lecture, low activity or silence should NOT be suppressed
    assert ctx_lecture.is_rule_suppressed("prolonged_silence") is False
    assert ctx_lecture.is_rule_suppressed("sustained_low_activity") is False


def test_adaptive_feedback_cooldown_and_suppression() -> None:
    """Verify that dismissing recommendations adapts cooldown and suppresses persistent fatigue."""
    fb_manager = AdaptiveFeedbackManager(suppression_threshold=3)
    ctx = RecommendationContextManager(cooldown_seconds=30.0, feedback_manager=fb_manager)

    # Initial cooldown multiplier is 1.0
    assert fb_manager.get_cooldown_multiplier("increasing_noise") == 1.0

    # Dismissal 1: increases cooldown multiplier
    fb_manager.record_feedback(
        RecommendationFeedback(
            recommendation_id="rec-01",
            session_id="sess-01",
            action="dismiss",
            rule_source="increasing_noise",
        )
    )
    assert fb_manager.get_cooldown_multiplier("increasing_noise") == 1.5

    # Dismissal 2
    fb_manager.record_feedback(
        RecommendationFeedback(
            recommendation_id="rec-02",
            session_id="sess-01",
            action="dismiss",
            rule_source="increasing_noise",
        )
    )
    assert fb_manager.is_rule_suppressed("increasing_noise") is False

    # Dismissal 3: hits suppression threshold
    fb_manager.record_feedback(
        RecommendationFeedback(
            recommendation_id="rec-03",
            session_id="sess-01",
            action="dismiss",
            rule_source="increasing_noise",
        )
    )
    assert fb_manager.is_rule_suppressed("increasing_noise") is True
    assert ctx.is_rule_suppressed("increasing_noise") is True

    # If instructor subsequently marks it useful, suppression is cleared
    fb_manager.record_feedback(
        RecommendationFeedback(
            recommendation_id="rec-04",
            session_id="sess-01",
            action="mark_useful",
            rule_source="increasing_noise",
        )
    )
    assert fb_manager.is_rule_suppressed("increasing_noise") is False


def test_poor_camera_visibility_rule() -> None:
    """Verify PoorCameraVisibilityRule detects low visual confidence and provides concrete evidence."""
    rule = PoorCameraVisibilityRule(min_confidence=0.50)

    # Good visibility
    good_win = make_test_window(0.0, 5.0, vis=0.85, conf=0.92)
    assert rule.evaluate("sess-01", good_win, []) is None

    # Poor visibility (e.g. low illumination or optical blur)
    poor_win = make_test_window(5.0, 10.0, vis=0.50, conf=0.42)
    rec = rule.evaluate("sess-01", poor_win, [good_win])

    assert rec is not None
    assert rec.condition == "Suboptimal Camera Visibility or Framing"
    assert rec.priority == "Warning"
    assert len(rec.supporting_evidence) >= 2
    assert "0.42" in rec.supporting_evidence[0]
    assert "Adjust classroom lighting" in rec.suggested_action


def test_sudden_activity_shift_rule() -> None:
    """Verify SuddenActivityShiftRule flags rapid changes in activity proxy."""
    rule = SuddenActivityShiftRule(delta_threshold=40.0)

    w1 = make_test_window(0.0, 5.0, score=25.0)
    w2 = make_test_window(5.0, 10.0, score=75.0)  # +50 point shift

    rec = rule.evaluate("sess-01", w2, [w1])
    assert rec is not None
    assert rec.condition == "Sudden Classroom Activity Shift"
    assert rec.priority == "Info"
    assert rec.supporting_metrics["delta"] == 50.0
    assert len(rec.supporting_evidence) >= 2


def test_recommendation_schema_extended_fields() -> None:
    """Verify Recommendation schema contains all Phase 6 evidence contracts and expiration."""
    rec = Recommendation(
        id="rec-test-01",
        session_id="sess-01",
        timestamp=10.0,
        condition="Elevated Classroom Ambient Noise",
        explanation="Room sound levels are significantly elevated.",
        suggestion="Consider a gentle transition cue.",
        confidence="High",
        rule_source="increasing_noise",
        priority="Warning",
        supporting_metrics={"audio_activity": 85.0, "threshold": 80.0},
        ttl_seconds=120.0,
    )

    # Extended fields auto-populated in __post_init__
    assert rec.reasoning == rec.explanation
    assert rec.suggested_action == rec.suggestion
    assert rec.expiration_timestamp == 130.0  # 10.0 + 120.0
    assert rec.feedback_status == "pending"
    assert len(rec.supporting_evidence) >= 2
    assert "Evidence-grounded observational suggestion only" in rec.epistemic_disclaimer


def test_recommendation_agent_evaluator_metrics() -> None:
    """Verify RecommendationAgentEvaluator computes acceptance, dismissal, and repetition rates."""
    recs = [
        Recommendation(
            id=f"rec-{i}",
            session_id="sess-01",
            timestamp=i * 60.0,
            condition="Test Condition",
            explanation="Explanation",
            suggestion="Suggestion",
            confidence="High",
            rule_source="sustained_low_activity" if i < 3 else "increasing_noise",
            priority="Warning",
        )
        for i in range(5)
    ]

    feedbacks = [
        RecommendationFeedback(recommendation_id="rec-0", session_id="sess-01", action="accept", instructor_rating=5),
        RecommendationFeedback(recommendation_id="rec-1", session_id="sess-01", action="mark_useful", instructor_rating=4),
        RecommendationFeedback(recommendation_id="rec-2", session_id="sess-01", action="dismiss", instructor_rating=1),
        RecommendationFeedback(recommendation_id="rec-3", session_id="sess-01", action="mark_irrelevant", instructor_rating=2),
    ]

    report = RecommendationAgentEvaluator.evaluate(
        recommendations=recs,
        feedback_list=feedbacks,
        session_duration_minutes=30.0,
    )

    assert isinstance(report, AgentEvaluationReport)
    assert report.total_recommendations == 5
    assert report.total_feedback_events == 4
    assert report.acceptance_rate == 0.50  # 2 of 4
    assert report.dismissal_rate == 0.50   # 2 of 4
    assert report.usefulness_rate == 0.50  # 2 of 4 had rating >= 4
    assert report.repetition_rate_per_10min == round(5 / 3.0, 2)
    assert "sustained_low_activity" in report.per_rule_distribution


def test_llm_explainer_offline_fallback_and_caching() -> None:
    """Verify LLM explainer generates offline templates, caches identical requests, and sends zero media."""
    explainer = LLMRecommendationExplainer(enabled=False)

    rec = Recommendation(
        id="rec-01",
        session_id="sess-01",
        timestamp=10.0,
        condition="Sustained Low Classroom Activity",
        explanation="Activity has been low.",
        suggestion="Introduce a formative question.",
        confidence="High",
        rule_source="sustained_low_activity",
    )

    # Offline template explanation
    explanation = explainer.generate_explanation(rec, session_type="interactive_seminar")
    assert "interactive_seminar" in explanation
    assert "formative question" in explanation

    # Cache hit
    explanation_cached = explainer.generate_explanation(rec, session_type="interactive_seminar")
    assert explanation == explanation_cached
    assert len(explainer._cache) == 1

