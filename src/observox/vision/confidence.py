"""Lighting analysis, frame quality checks, and contrast enhancement utilities."""

from __future__ import annotations

from typing import Dict, Tuple, Union
import cv2
import numpy as np


def evaluate_frame_lighting(
    frame: np.ndarray,
    low_light_threshold: float = 35.0,
) -> Tuple[bool, float]:
    """Assess whether a frame has low lighting conditions via mean grayscale luminance.

    Args:
        frame: BGR image array from OpenCV.
        low_light_threshold: Mean luminance boundary below which low light is flagged.

    Returns:
        Tuple[bool, float]: (is_low_light, mean_brightness)
    """
    if frame is None or frame.size == 0:
        return True, 0.0

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    brightness = float(np.mean(gray))
    is_low_light = brightness < low_light_threshold
    return is_low_light, brightness


def evaluate_lighting_detailed(
    frame: np.ndarray,
    low_threshold: float = 40.0,
    high_threshold: float = 215.0,
) -> Dict[str, Union[float, str, bool]]:
    """Perform a comprehensive photometric and dynamic range assessment on a frame.

    Args:
        frame: BGR image array from OpenCV.
        low_threshold: Mean luminance below which frame is considered underexposed.
        high_threshold: Mean luminance above which frame is considered overexposed.

    Returns:
        Dict: Photometric assessment including mean luminance, contrast (std dev),
              underexposed ratio, overexposed ratio, and lighting status classification.
    """
    if frame is None or frame.size == 0:
        return {
            "mean_luminance": 0.0,
            "contrast": 0.0,
            "underexposed_ratio": 1.0,
            "overexposed_ratio": 0.0,
            "status": "empty",
            "is_acceptable": False,
        }

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    mean_lum = float(np.mean(gray))
    contrast = float(np.std(gray))

    # Pixel fraction below 20 (shadow clip) and above 240 (highlight blowout)
    total_pixels = float(gray.size)
    underexposed_ratio = float(np.count_nonzero(gray < 20) / total_pixels)
    overexposed_ratio = float(np.count_nonzero(gray > 240) / total_pixels)

    if mean_lum < low_threshold or underexposed_ratio > 0.40:
        status = "underexposed"
        is_acceptable = False
    elif mean_lum > high_threshold or overexposed_ratio > 0.40:
        status = "overexposed"
        is_acceptable = False
    elif contrast < 18.0:
        status = "low_contrast"
        is_acceptable = False
    elif underexposed_ratio > 0.25 and overexposed_ratio > 0.15:
        status = "backlit"
        is_acceptable = False
    else:
        status = "optimal"
        is_acceptable = True

    return {
        "mean_luminance": round(mean_lum, 2),
        "contrast": round(contrast, 2),
        "underexposed_ratio": round(underexposed_ratio, 4),
        "overexposed_ratio": round(overexposed_ratio, 4),
        "status": status,
        "is_acceptable": is_acceptable,
    }


def evaluate_frame_blur(
    frame: np.ndarray,
    blur_threshold: float = 60.0,
) -> Tuple[bool, float]:
    """Measure frame blur using the variance of the Laplacian filter.

    Sharp images have high frequency edges yielding high variance; blurred images
    exhibit significantly diminished edge variance.

    Args:
        frame: BGR image array from OpenCV.
        blur_threshold: Variance threshold below which frame is considered blurred.

    Returns:
        Tuple[bool, float]: (is_blurred, blur_score)
    """
    if frame is None or frame.size == 0:
        return True, 0.0

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    is_blurred = laplacian_var < blur_threshold
    return is_blurred, round(laplacian_var, 2)


def enhance_lighting_clahe(
    frame: np.ndarray,
    clip_limit: float = 2.0,
    tile_grid_size: Tuple[int, int] = (8, 8),
) -> np.ndarray:
    """Enhance low-light or backlit frames using Contrast Limited Adaptive Histogram Equalization.

    Converts BGR to LAB color space, applies CLAHE exclusively to the L (luminance)
    channel to preserve color fidelity, then converts back to BGR.

    Args:
        frame: Input BGR image array.
        clip_limit: Threshold for contrast limiting.
        tile_grid_size: Size of grid for histogram equalization.

    Returns:
        np.ndarray: Contrast-enhanced BGR image array.
    """
    if frame is None or frame.size == 0:
        return frame

    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)

    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=tile_grid_size)
    cl = clahe.apply(l_channel)

    merged_lab = cv2.merge((cl, a_channel, b_channel))
    enhanced_bgr = cv2.cvtColor(merged_lab, cv2.COLOR_LAB2BGR)
    return enhanced_bgr
