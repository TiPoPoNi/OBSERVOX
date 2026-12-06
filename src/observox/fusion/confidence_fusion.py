"""Dynamic weight reallocation, confidence discounting, and quality calibration.

Calculates adaptive sensor weights based on observable signal health (visual quality,
acoustic noise floor, clipping, VAD confidence) and measures cross-modal agreement.
Enforces epistemic safeguards: observable activity is strictly a physical proxy.
"""

from __future__ import annotations

from typing import Tuple


def compute_dynamic_modality_weights(
    has_visual: bool,
    has_audio: bool,
    base_w_visual: float = 0.40,
    base_w_audio: float = 0.40,
    base_w_movement: float = 0.20,
    visual_quality: float = 1.0,
    audio_quality: float = 1.0,
    mean_detection_confidence: float = 0.80,
) -> Tuple[float, float, float, float]:
    """Compute quality-adaptive modality weights and overall signal confidence.

    Dynamically discounts degraded sensors (e.g. blurred camera or clipped audio)
    and smoothly shifts reliance to the more reliable sensor.

    Args:
        has_visual: Whether visual frames were captured in the window.
        has_audio: Whether acoustic frames were captured in the window.
        base_w_visual: Nominal baseline weight for visual presence.
        base_w_audio: Nominal baseline weight for audio activity.
        base_w_movement: Nominal baseline weight for participant movement.
        visual_quality: Visual quality score [0.0, 1.0].
        audio_quality: Acoustic quality score [0.0, 1.0].
        mean_detection_confidence: Average face detector confidence [0.0, 1.0].

    Returns:
        Tuple[float, float, float, float]: (effective_w_visual, effective_w_audio, effective_w_movement, confidence)
    """
    if not has_visual and not has_audio:
        return 0.0, 0.0, 0.0, 0.0

    # 1. Video Only Fallback
    if has_visual and not has_audio:
        v_health = max(0.2, min(1.0, visual_quality * (mean_detection_confidence if mean_detection_confidence > 0 else 0.8)))
        tot = base_w_visual + base_w_movement
        w_v = (base_w_visual / tot) if tot > 0 else 0.70
        w_m = (base_w_movement / tot) if tot > 0 else 0.30
        w_a = 0.0
        # Calibrated single-modality confidence penalty
        confidence = round(0.65 * v_health, 3)
        return w_v, w_a, w_m, confidence

    # 2. Audio Only Fallback
    if has_audio and not has_visual:
        a_health = max(0.2, min(1.0, audio_quality))
        confidence = round(0.55 * a_health, 3)
        return 0.0, 1.0, 0.0, confidence

    # 3. Dual-Modality Quality-Adaptive Weighting
    v_health = max(0.1, min(1.0, visual_quality * (mean_detection_confidence if mean_detection_confidence > 0 else 0.8)))
    a_health = max(0.1, min(1.0, audio_quality))

    # Modulate base weights by quality health factor
    adj_w_v = base_w_visual * v_health
    adj_w_m = base_w_movement * v_health
    adj_w_a = base_w_audio * a_health

    total = adj_w_v + adj_w_m + adj_w_a
    if total <= 0:
        total = 1.0

    w_v = adj_w_v / total
    w_m = adj_w_m / total
    w_a = adj_w_a / total

    # Combined dual-modality confidence
    harmonic_health = (2.0 * v_health * a_health) / (v_health + a_health)
    confidence = min(1.0, max(0.3, round(harmonic_health, 3)))

    return w_v, w_a, w_m, confidence


def rebalance_modality_weights(
    has_visual: bool,
    has_audio: bool,
    base_w_visual: float = 0.40,
    base_w_audio: float = 0.40,
    base_w_movement: float = 0.20,
    mean_detection_confidence: float = 0.80,
) -> Tuple[float, float, float, float]:
    """Rebalance modality weights and compute confidence discount based on presence.

    Legacy interface maintained for 100% backward compatibility.

    Returns:
        Tuple[float, float, float, float]: (w_v, w_a, w_m, confidence)
    """
    if has_visual and has_audio:
        total = base_w_visual + base_w_audio + base_w_movement
        w_v = (base_w_visual / total) if total > 0 else 0.40
        w_a = (base_w_audio / total) if total > 0 else 0.40
        w_m = (base_w_movement / total) if total > 0 else 0.20
        det_conf = max(0.5, mean_detection_confidence) if mean_detection_confidence > 0 else 0.80
        confidence = min(1.0, det_conf)
        return w_v, w_a, w_m, confidence

    elif has_visual and not has_audio:
        total = base_w_visual + base_w_movement
        w_v = (base_w_visual / total) if total > 0 else 0.70
        w_m = (base_w_movement / total) if total > 0 else 0.30
        w_a = 0.0
        confidence = 0.65 * (mean_detection_confidence if mean_detection_confidence > 0 else 0.80)
        return w_v, w_a, w_m, confidence

    elif has_audio and not has_visual:
        return 0.0, 1.0, 0.0, 0.55

    return 0.0, 0.0, 0.0, 0.0


def compute_modality_agreement(visual_presence: float, audio_activity: float) -> float:
    """Calculate agreement between visual observation and acoustic participation.

    Args:
        visual_presence: Normalized visual presence [0.0, 1.0].
        audio_activity: Normalized audio activity [0.0, 1.0].

    Returns:
        float: Agreement metric in range [0.0, 1.0], where 1.0 denotes identical relative activity.
    """
    vp = max(0.0, min(1.0, visual_presence))
    aa = max(0.0, min(1.0, audio_activity))
    delta = abs(vp - aa)
    return round(1.0 - delta, 3)


def classify_activity_label(
    score: float,
    confidence: float,
    low_threshold: float = 30.0,
    high_threshold: float = 70.0,
    min_confidence: float = 0.30,
) -> str:
    """Classify 0-100 activity score and confidence into a transparent label string.

    Uses strictly descriptive behavioral terminology ("Low observed activity", etc.)
    rather than unscientific internal mental claims.
    """
    if confidence < min_confidence:
        return "Insufficient data"
    if score < low_threshold:
        return "Low observed activity"
    if score < high_threshold:
        return "Moderate observed activity"
    return "High observed activity"
