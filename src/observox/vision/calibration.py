"""Camera calibration, environmental quality checks, and positioning guidance."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Optional, Tuple, Union
import numpy as np

from observox.core.schemas.vision import FaceBoundingBox, RawDetection
from observox.vision.confidence import evaluate_frame_blur, evaluate_lighting_detailed


@dataclass(frozen=True)
class CameraQualityReport:
    """Comprehensive camera quality and positioning diagnostic report."""

    resolution: Tuple[int, int]
    aspect_ratio: str
    lighting_status: str
    mean_luminance: float
    contrast: float
    is_blurred: bool
    blur_score: float
    face_count: int
    face_coverage_ratio: float
    positioning_status: str
    recommendations: List[str] = field(default_factory=list)
    is_ready_for_session: bool = True

    def to_dict(self) -> dict[str, Any]:
        """Convert diagnostic report to dictionary."""
        return {
            "resolution": f"{self.resolution[0]}x{self.resolution[1]}",
            "aspect_ratio": self.aspect_ratio,
            "lighting_status": self.lighting_status,
            "mean_luminance": self.mean_luminance,
            "contrast": self.contrast,
            "is_blurred": self.is_blurred,
            "blur_score": self.blur_score,
            "face_count": self.face_count,
            "face_coverage_ratio": round(self.face_coverage_ratio, 4),
            "positioning_status": self.positioning_status,
            "recommendations": list(self.recommendations),
            "is_ready_for_session": self.is_ready_for_session,
        }


class CameraQualityAssessor:
    """Evaluates video feed quality, environmental illumination, and camera positioning."""

    def __init__(
        self,
        min_blur_score: float = 60.0,
        min_face_coverage: float = 0.005,
        max_face_coverage: float = 0.35,
    ) -> None:
        """Initialize camera quality assessor.

        Args:
            min_blur_score: Minimum Laplacian variance for non-blurry video.
            min_face_coverage: Minimum total face area ratio indicating acceptable distance.
            max_face_coverage: Maximum total face area ratio before warning faces are too close.
        """
        self.min_blur_score = min_blur_score
        self.min_face_coverage = min_face_coverage
        self.max_face_coverage = max_face_coverage

    def assess_frame(
        self,
        frame: np.ndarray,
        detected_faces: Optional[Union[List[RawDetection], List[FaceBoundingBox]]] = None,
    ) -> CameraQualityReport:
        """Evaluate a sample frame and generate a camera quality diagnostic report.

        Args:
            frame: BGR frame array from OpenCV.
            detected_faces: Optional list of RawDetection or FaceBoundingBox objects.

        Returns:
            CameraQualityReport: Comprehensive quality evaluation and positioning advice.
        """
        if frame is None or frame.size == 0:
            return CameraQualityReport(
                resolution=(0, 0),
                aspect_ratio="unknown",
                lighting_status="empty",
                mean_luminance=0.0,
                contrast=0.0,
                is_blurred=True,
                blur_score=0.0,
                face_count=0,
                face_coverage_ratio=0.0,
                positioning_status="no_frame",
                recommendations=["Video frame is empty or camera device is disconnected."],
                is_ready_for_session=False,
            )

        h, w = frame.shape[:2]
        gcd = np.gcd(w, h)
        aspect_ratio = f"{w // gcd}:{h // gcd}" if gcd > 0 else f"{w}:{h}"

        # 1. Photometric Assessment
        lighting = evaluate_lighting_detailed(frame)
        lighting_status = str(lighting["status"])

        # 2. Focus / Blur Assessment
        is_blurred, blur_score = evaluate_frame_blur(frame, blur_threshold=self.min_blur_score)

        # 3. Face Positioning Assessment
        faces = detected_faces or []
        face_count = len(faces)
        total_face_area = 0.0

        for f in faces:
            bbox = f.bbox if isinstance(f, RawDetection) else f
            total_face_area += float(bbox.w * bbox.h)

        frame_area = float(w * h)
        face_coverage_ratio = total_face_area / frame_area if frame_area > 0 else 0.0

        recommendations: List[str] = []
        positioning_status = "optimal"

        # Illumination recommendations
        if lighting_status == "underexposed":
            recommendations.append(
                "Classroom lighting is dim (mean luminance < 40). Increase ambient room lighting to improve face detection."
            )
        elif lighting_status == "overexposed":
            recommendations.append(
                "High glare or overexposure detected. Adjust window blinds or reposition camera away from direct light sources."
            )
        elif lighting_status == "backlit":
            recommendations.append(
                "Severe backlighting detected (bright background, dark foreground). Avoid placing camera facing windows."
            )
        elif lighting_status == "low_contrast":
            recommendations.append(
                "Low image contrast detected. Ensure adequate lighting differentiation across the classroom."
            )

        # Focus / Blur recommendations
        if is_blurred:
            recommendations.append(
                f"Camera feed is blurry (edge variance {blur_score:.1f} < {self.min_blur_score:.1f}). Check camera focus ring or clean lens."
            )

        # Positioning recommendations
        if face_count == 0:
            positioning_status = "no_faces_detected"
            recommendations.append(
                "No participants detected in frame. Ensure camera is pointed towards student desks."
            )
        elif face_coverage_ratio < self.min_face_coverage:
            positioning_status = "too_far"
            recommendations.append(
                "Participants appear very distant. Consider moving camera closer or zooming in to capture facial features reliably."
            )
        elif face_coverage_ratio > self.max_face_coverage:
            positioning_status = "too_close"
            recommendations.append(
                "Participants are very close to camera. Widen field of view to capture the whole seating area."
            )

        # Determine overall readiness
        is_ready = (not is_blurred) and (lighting_status in ("optimal", "low_contrast"))

        return CameraQualityReport(
            resolution=(w, h),
            aspect_ratio=aspect_ratio,
            lighting_status=lighting_status,
            mean_luminance=float(lighting["mean_luminance"]),
            contrast=float(lighting["contrast"]),
            is_blurred=is_blurred,
            blur_score=blur_score,
            face_count=face_count,
            face_coverage_ratio=face_coverage_ratio,
            positioning_status=positioning_status,
            recommendations=recommendations,
            is_ready_for_session=is_ready,
        )

