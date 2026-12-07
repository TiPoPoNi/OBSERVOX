"""Face detection module using MediaPipe Face Detector Tasks API with adaptive preprocessing.

Provides local-first, privacy-preserving face detection without biometric
feature extraction, facial recognition, or cloud transmission. Includes CLAHE
contrast enhancement for adverse lighting conditions and frame quality diagnostics.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

from observox.config.logging_config import get_logger
from observox.core.exceptions import ModelNotFoundError
from observox.core.schemas.vision import FaceBoundingBox, RawDetection
from observox.vision.confidence import (
    enhance_lighting_clahe,
    evaluate_frame_blur,
    evaluate_lighting_detailed,
)

logger = get_logger("observox.vision.detector")


class FaceDetectorWrapper:
    """Local face detector using MediaPipe Tasks FaceDetector with adaptive lighting enhancement."""

    def __init__(
        self,
        model_path: Path | str,
        min_detection_confidence: float = 0.5,
        auto_enhance_lighting: bool = True,
        min_blur_score: float = 60.0,
        allow_network_download: bool = False,
    ) -> None:
        """Initialize the local FaceDetector.

        Args:
            model_path: Path to the local .task or .tflite model file.
            min_detection_confidence: Minimum score threshold (0.0 to 1.0).
            auto_enhance_lighting: Whether to automatically apply CLAHE on low-light/backlit frames.
            min_blur_score: Laplacian variance threshold for blur identification.
            allow_network_download: Opt-in flag to download model weights if missing locally.
                Defaults to False to enforce strictly offline execution.

        Raises:
            ModelNotFoundError: If the model file is not present locally.
        """
        self.model_path = Path(model_path)
        self.min_confidence = min_detection_confidence
        self.auto_enhance_lighting = auto_enhance_lighting
        self.min_blur_score = min_blur_score

        if not self.model_path.exists():
            if allow_network_download:
                try:
                    import urllib.request

                    self.model_path.parent.mkdir(parents=True, exist_ok=True)
                    url = "https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.task"
                    logger.info("Local model not found at '%s'. Downloading MediaPipe weights...", self.model_path)
                    urllib.request.urlretrieve(url, str(self.model_path))
                except Exception as e:
                    logger.warning("Auto-download of face detector model failed: %s", e)
                    raise ModelNotFoundError(
                        f"MediaPipe face detector model file not found at '{self.model_path}'. "
                        "Run `python scripts/setup_models.py` or download into data/models/ before starting."
                    ) from e
            else:
                raise ModelNotFoundError(
                    f"MediaPipe face detector model file not found at '{self.model_path}'. "
                    "Offline mode is active; run `python scripts/setup_models.py` to stage the model locally."
                )

        logger.info(
            "Initializing MediaPipe FaceDetector using model '%s' (min_confidence=%.2f, auto_enhance=%s)",
            self.model_path.name,
            self.min_confidence,
            self.auto_enhance_lighting,
        )

        base_options = mp_python.BaseOptions(
            model_asset_path=str(self.model_path),
            delegate=mp_python.BaseOptions.Delegate.CPU,
        )
        options = vision.FaceDetectorOptions(
            base_options=base_options,
            min_detection_confidence=self.min_confidence,
        )
        self._detector: Optional[vision.FaceDetector] = vision.FaceDetector.create_from_options(options)

    def detect_faces(
        self,
        frame: np.ndarray,
        timestamp: float = 0.0,
        force_clahe: bool = False,
    ) -> Tuple[List[RawDetection], Dict[str, Any]]:
        """Process an OpenCV BGR frame and return detected face bounding boxes.

        Applies CLAHE dynamic contrast enhancement if low light or severe backlighting is detected.

        Args:
            frame: BGR numpy ndarray from OpenCV.
            timestamp: Relative or wall-clock timestamp in seconds.
            force_clahe: Force CLAHE contrast enhancement regardless of lighting score.

        Returns:
            Tuple[List[RawDetection], Dict[str, Any]]: Detected faces and metadata.
        """
        if self._detector is None:
            raise RuntimeError("FaceDetector has already been closed.")

        if frame is None or frame.size == 0:
            return [], {
                "error": "Empty frame",
                "low_light": False,
                "brightness": 0.0,
                "contrast": 0.0,
                "is_blurred": True,
                "blur_score": 0.0,
                "lighting_status": "empty",
                "enhanced_applied": False,
            }

        frame_h, frame_w = frame.shape[:2]

        # 1. Evaluate lighting and blur diagnostics
        lighting = evaluate_lighting_detailed(frame)
        is_low_light = str(lighting["status"]) in ("underexposed", "backlit", "low_contrast")
        brightness = float(lighting["mean_luminance"])
        contrast = float(lighting["contrast"])
        lighting_status = str(lighting["status"])

        is_blurred, blur_score = evaluate_frame_blur(frame, blur_threshold=self.min_blur_score)

        # 2. Adaptive contrast enhancement
        enhanced_applied = False
        inference_frame = frame
        if force_clahe or (self.auto_enhance_lighting and is_low_light):
            inference_frame = enhance_lighting_clahe(frame)
            enhanced_applied = True

        # MediaPipe expects RGB format
        rgb_frame = cv2.cvtColor(inference_frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

        # 3. Run offline inference
        result = self._detector.detect(mp_image)

        detections: List[RawDetection] = []
        if result and result.detections:
            for det in result.detections:
                score = 0.0
                if det.categories:
                    score = float(det.categories[0].score or 0.0)

                # Clamp bounding box to frame boundaries
                box = det.bounding_box
                x = max(0, min(int(box.origin_x), frame_w - 1))
                y = max(0, min(int(box.origin_y), frame_h - 1))
                w = max(1, min(int(box.width), frame_w - x))
                h = max(1, min(int(box.height), frame_h - y))

                bbox = FaceBoundingBox(
                    x=x,
                    y=y,
                    w=w,
                    h=h,
                    norm_x=x / frame_w,
                    norm_y=y / frame_h,
                    norm_w=w / frame_w,
                    norm_h=h / frame_h,
                )
                detections.append(
                    RawDetection(
                        bbox=bbox,
                        confidence=score,
                        timestamp=timestamp,
                    )
                )

        metadata: Dict[str, Any] = {
            "frame_width": frame_w,
            "frame_height": frame_h,
            "face_count": len(detections),
            "low_light": is_low_light,
            "brightness": brightness,
            "contrast": contrast,
            "is_blurred": is_blurred,
            "blur_score": blur_score,
            "lighting_status": lighting_status,
            "enhanced_applied": enhanced_applied,
        }

        return detections, metadata

    def close(self) -> None:
        """Release MediaPipe detector resources."""
        if self._detector is not None:
            self._detector.close()
            self._detector = None
            logger.info("FaceDetector resources released.")

    def __enter__(self) -> "FaceDetectorWrapper":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()
