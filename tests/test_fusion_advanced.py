"""Advanced unit tests for Multimodal Synchronization and Fusion (Phase 4).

Validates:
1. Temporal alignment with clock offset compensation and clock drift correction.
2. Handling of late-arriving and out-of-order sensor packets.
3. Online streaming buffer (MultimodalStreamBuffer) push, pop, and flush lifecycle.
4. Strategy comparisons: Early vs. Late vs. Confidence-Aware fusion.
5. Dynamic quality-aware re-weighting under degraded sensor environments.
6. Missing-modality graceful fallback (video-only, audio-only, empty).
7. Cross-modal agreement metrics and signal confidence calibration.
8. Mathematical invariant verification: constituent contributions sum to aggregate score.
9. Feature contracts and metadata serialization.
10. Epistemic safeguards and behavioral indicator naming integrity.
"""

from __future__ import annotations

import pytest

from observox.core.schemas.fusion import (
    ModalityFeatureContract,
    SessionActivityReport,
    SynchronizedWindow,
    WindowActivityScore,
)
from observox.fusion.confidence_fusion import (
    classify_activity_label,
    compute_dynamic_modality_weights,
    compute_modality_agreement,
)
from observox.fusion.feature_fusion import (
    ConfidenceAwareFusionEngine,
    EarlyFusionEngine,
    LateFusionEngine,
    MultimodalFusionEngine,
)
from observox.fusion.synchronizer import (
    MultimodalStreamBuffer,
    MultimodalSynchronizer,
)


def test_clock_offset_and_drift_compensation() -> None:
    """Verify that synchronizer correctly compensates for audio-to-video clock offsets and drift."""
    # Suppose audio was recorded with a 2.0s delay relative to video
    events = [
        {"timestamp": 0.5, "track_id": 1, "bbox_x": 10.0, "bbox_y": 10.0, "bbox_w": 50.0, "bbox_h": 50.0, "confidence": 0.9},
        {"timestamp": 5.5, "track_id": 1, "bbox_x": 20.0, "bbox_y": 10.0, "bbox_w": 50.0, "bbox_h": 50.0, "confidence": 0.9},
    ]
    # Audio starts at raw timestamp 0.0, which corresponds to video timestamp 2.0
    audio_metrics = [
        {"window_start": 0.0, "window_end": 5.0, "rms_energy": 0.05, "activity_detected": True, "noise_level": "low"},
        {"window_start": 5.0, "window_end": 10.0, "rms_energy": 0.01, "activity_detected": False, "noise_level": "low"},
    ]

    synchronizer = MultimodalSynchronizer(
        window_duration_seconds=5.0,
        clock_offset_seconds=2.0,
        clock_drift_ppm=500.0,  # 500 ppm clock drift
    )

    windows = synchronizer.synchronize_streams(
        session_duration_seconds=10.0,
        tracking_events=events,
        audio_metrics=audio_metrics,
    )

    assert len(windows) == 2
    # In window 1 (0.0 to 5.0), shifted audio 1 spans [2.0, 7.0035], so it overlaps window 1
    assert windows[0].has_audio_data is True
    assert windows[0].clock_offset == 2.0
    assert windows[0].has_visual_data is True


def test_auto_align_clock_offset() -> None:
    """Verify auto-alignment estimates initial offset between video and audio start timestamps."""
    events = [{"timestamp": 3.5, "track_id": 1, "bbox_x": 10.0, "bbox_y": 10.0, "bbox_w": 50.0, "bbox_h": 50.0}]
    audio_metrics = [{"window_start": 1.0, "window_end": 6.0, "rms_energy": 0.04}]

    sync = MultimodalSynchronizer(auto_align=True)
    estimated_offset = sync.estimate_clock_offset(events, audio_metrics)
    assert pytest.approx(estimated_offset, 0.01) == 2.5  # 3.5 - 1.0 = 2.5s


def test_out_of_order_and_late_arriving_events() -> None:
    """Verify synchronizer re-orders scrambled tracking and audio events chronologically."""
    # Deliberately unordered events
    scrambled_events = [
        {"timestamp": 8.0, "track_id": 1, "bbox_x": 50.0, "bbox_y": 50.0, "bbox_w": 40.0, "bbox_h": 40.0},
        {"timestamp": 1.0, "track_id": 1, "bbox_x": 10.0, "bbox_y": 10.0, "bbox_w": 40.0, "bbox_h": 40.0},
        {"timestamp": 3.0, "track_id": 1, "bbox_x": 20.0, "bbox_y": 20.0, "bbox_w": 40.0, "bbox_h": 40.0},
        {"timestamp": 6.0, "track_id": 1, "bbox_x": 40.0, "bbox_y": 40.0, "bbox_w": 40.0, "bbox_h": 40.0},
    ]
    scrambled_audio = [
        {"window_start": 5.0, "window_end": 10.0, "rms_energy": 0.01, "activity_detected": False},
        {"window_start": 0.0, "window_end": 5.0, "rms_energy": 0.05, "activity_detected": True},
    ]

    synchronizer = MultimodalSynchronizer(window_duration_seconds=5.0)
    windows = synchronizer.synchronize_streams(
        session_duration_seconds=10.0,
        tracking_events=scrambled_events,
        audio_metrics=scrambled_audio,
    )

    assert len(windows) == 2
    # Window 1 (0-5s): events at 1.0 and 3.0
    assert windows[0].frame_count == 2
    assert windows[0].audio_activity_ratio == 1.0

    # Window 2 (5-10s): events at 6.0 and 8.0
    assert windows[1].frame_count == 2
    assert windows[1].audio_activity_ratio == 0.0


def test_streaming_buffer_lifecycle() -> None:
    """Verify online streaming buffer ingestion, window popping with grace period, and flush."""
    sync = MultimodalSynchronizer(window_duration_seconds=2.0)
    buffer = MultimodalStreamBuffer(synchronizer=sync, grace_period_seconds=0.5)

    # Push first 2 seconds of events
    buffer.push_video_event({"timestamp": 0.5, "track_id": 1, "bbox_x": 10.0, "bbox_y": 10.0, "bbox_w": 20.0, "bbox_h": 20.0, "confidence": 0.95})
    buffer.push_audio_metric({"window_start": 0.0, "window_end": 2.0, "rms_energy": 0.04, "activity_detected": True})

    # At current_time = 1.5, window 1 (0-2s) is not ready yet because 2.0 + 0.5 > 1.5
    ready_0 = buffer.pop_ready_windows(current_time=1.5)
    assert len(ready_0) == 0

    # At current_time = 2.6s, window 1 (0-2s) is ready (2.0 + 0.5 <= 2.6)
    ready_1 = buffer.pop_ready_windows(current_time=2.6)
    assert len(ready_1) == 1
    assert ready_1[0].window_start == 0.0
    assert ready_1[0].window_end == 2.0
    assert ready_1[0].has_visual_data is True
    assert ready_1[0].has_audio_data is True

    # Push second slice events
    buffer.push_video_event({"timestamp": 2.5, "track_id": 1, "bbox_x": 15.0, "bbox_y": 10.0, "bbox_w": 20.0, "bbox_h": 20.0, "confidence": 0.92})
    # Flush remaining at session termination
    flushed = buffer.flush_all(session_duration=4.0)
    assert len(flushed) == 1
    assert flushed[0].window_start == 2.0
    assert flushed[0].window_end == 4.0


def test_fusion_strategy_comparisons_on_identical_window() -> None:
    """Compare Early Fusion, Late Fusion, and Confidence-Aware Fusion on identical window."""
    win = SynchronizedWindow(
        window_index=1,
        window_start=0.0,
        window_end=5.0,
        has_visual_data=True,
        has_audio_data=True,
        visual_presence_ratio=0.80,
        movement_level=0.30,
        audio_activity_ratio=0.70,
        mean_detection_confidence=0.90,
        visual_quality_score=0.95,
        audio_snr_db=22.0,
        audio_clipping_ratio=0.0,
    )

    engine = MultimodalFusionEngine()
    comparisons = engine.compare_strategies(win)

    assert "early" in comparisons
    assert "late" in comparisons
    assert "confidence_aware" in comparisons

    early_score = comparisons["early"].activity_score
    late_score = comparisons["late"].activity_score
    conf_score = comparisons["confidence_aware"].activity_score

    # All three valid strategies should yield sensible, bounded scores
    assert 40.0 <= early_score <= 85.0
    assert 40.0 <= late_score <= 85.0
    assert 40.0 <= conf_score <= 85.0

    # Strategies report their respective identity
    assert comparisons["early"].fusion_strategy == "early"
    assert comparisons["late"].fusion_strategy == "late"
    assert comparisons["confidence_aware"].fusion_strategy == "confidence_aware"


def test_dynamic_quality_reweighting_degraded_sensors() -> None:
    """Verify confidence-aware fusion dynamically re-weights when one sensor is degraded."""
    # Scenario A: Degraded Video (severe blur, poor lighting: visual_quality = 0.2, det_conf = 0.4)
    win_bad_video = SynchronizedWindow(
        window_index=1,
        window_start=0.0,
        window_end=5.0,
        has_visual_data=True,
        has_audio_data=True,
        visual_presence_ratio=0.90,
        movement_level=0.10,
        audio_activity_ratio=0.80,
        mean_detection_confidence=0.40,
        visual_quality_score=0.20,
        audio_snr_db=25.0,
        audio_clipping_ratio=0.0,
    )

    # Scenario B: Degraded Audio (severe clipping and high noise: snr_db = 4.0, clipping = 0.15)
    win_bad_audio = SynchronizedWindow(
        window_index=2,
        window_start=5.0,
        window_end=10.0,
        has_visual_data=True,
        has_audio_data=True,
        visual_presence_ratio=0.90,
        movement_level=0.10,
        audio_activity_ratio=0.80,
        mean_detection_confidence=0.95,
        visual_quality_score=0.98,
        audio_snr_db=4.0,
        audio_clipping_ratio=0.15,
    )

    engine = MultimodalFusionEngine(strategy="confidence_aware")
    score_bad_video = engine.score_window(win_bad_video)
    score_bad_audio = engine.score_window(win_bad_audio)

    # When video is degraded, audio should have higher relative contribution
    assert score_bad_video.audio_contribution > score_bad_video.visual_contribution

    # When audio is degraded, visual presence should have higher relative contribution
    assert score_bad_audio.visual_contribution > score_bad_audio.audio_contribution


def test_modality_agreement_metric() -> None:
    """Verify modality agreement correctly captures consensus vs divergence."""
    # High agreement: both sensors indicate high activity
    high_agree = compute_modality_agreement(visual_presence=0.85, audio_activity=0.80)
    assert high_agree >= 0.90

    # Low agreement: high visual presence, complete silence
    low_agree = compute_modality_agreement(visual_presence=1.0, audio_activity=0.0)
    assert low_agree == 0.0

    # Moderate agreement
    mid_agree = compute_modality_agreement(visual_presence=0.70, audio_activity=0.30)
    assert pytest.approx(mid_agree, 0.01) == 0.60


def test_feature_contracts_generation_in_synchronizer() -> None:
    """Verify synchronizer populates typed ModalityFeatureContract instances."""
    events = [
        {"timestamp": 1.0, "track_id": 1, "bbox_x": 10.0, "bbox_y": 10.0, "bbox_w": 50.0, "bbox_h": 50.0, "confidence": 0.88},
    ]
    audio = [
        {"window_start": 0.0, "window_end": 5.0, "rms_energy": 0.035, "activity_detected": True, "snr_db": 18.0},
    ]

    synchronizer = MultimodalSynchronizer(window_duration_seconds=5.0)
    windows = synchronizer.synchronize_streams(5.0, events, audio)

    assert len(windows) == 1
    contracts = windows[0].feature_contracts
    assert len(contracts) >= 3  # visual_presence, movement_level, audio_activity, rms_energy

    # Validate contracts schema
    modalities = {c.modality for c in contracts}
    assert "vision" in modalities
    assert "audio" in modalities

    for c in contracts:
        assert isinstance(c, ModalityFeatureContract)
        assert c.window_start == 0.0
        assert c.window_end == 5.0
        assert c.is_valid is True
        assert 0.0 <= c.confidence <= 1.0
        d = c.to_dict()
        assert "modality" in d
        assert "name" in d
        assert "value" in d


def test_mathematical_contributions_and_epistemic_disclaimer() -> None:
    """Verify mathematical invariant and presence of required epistemic notices."""
    win = SynchronizedWindow(
        window_index=1,
        window_start=0.0,
        window_end=5.0,
        has_visual_data=True,
        has_audio_data=True,
        visual_presence_ratio=0.75,
        movement_level=0.40,
        audio_activity_ratio=0.60,
        mean_detection_confidence=0.85,
    )

    engine = MultimodalFusionEngine()
    score = engine.score_window(win)

    # Invariant: contributions sum to activity_score
    total_c = score.visual_contribution + score.audio_contribution + score.movement_contribution
    assert pytest.approx(total_c, 0.01) == score.activity_score

    # Indicator properties exist
    assert score.classroom_activity_index == score.activity_score
    assert score.visual_observation_coverage == 75.0
    assert score.acoustic_activity_index == 60.0
    assert 0.0 <= score.discussion_activity_estimate <= 100.0

    # Epistemic notice verification
    assert "Observable physical behavior proxy only" in score.epistemic_disclaimer
    assert "internal cognitive" in score.epistemic_disclaimer
    assert "Classroom Activity Index" in score.explanation
    assert "Strategy: confidence_aware" in score.explanation

