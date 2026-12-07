"""Video input capture and visualization module with quality alerts and frame skipping.

Supports live webcams and uploaded video files using OpenCV.
Handles video decoding, frame resizing, resource safety, and overlay annotation
without persisting raw video frames to disk.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional, Tuple, Union

import cv2
import numpy as np

from observox.config.logging_config import get_logger
from observox.core.schemas.vision import TrackingFrameResult

logger = get_logger("observox.vision.capture")


class VideoSource:
    """Manages OpenCV video capture for live camera or recorded video file."""

    def __init__(
        self,
        source: Union[int, str, Path],
        target_width: int = 640,
        target_height: int = 480,
        frame_skip: int = 0,
    ) -> None:
        """Initialize video source.

        Args:
            source: Camera device index (int) or file system path (str/Path).
            target_width: Desired frame width for resizing.
            target_height: Desired frame height for resizing.
            frame_skip: Number of frames to skip between returned frames (0 for full rate).
        """
        self.source = source
        self.target_width = target_width
        self.target_height = target_height
        self.frame_skip = max(0, frame_skip)
        self._cap: Optional[cv2.VideoCapture] = None
        self.is_live: bool = isinstance(source, int)
        self._raw_frame_counter: int = 0

    def open(self) -> bool:
        """Open the video capture device or file.

        Returns:
            bool: True if video capture was successfully initialized.
        """
        self.release()

        src_arg = self.source
        if isinstance(src_arg, Path):
            src_arg = str(src_arg)

        logger.info("Opening video source: %s", src_arg)
        try:
            if self.is_live:
                # DirectShow on Windows for fast webcam init
                self._cap = cv2.VideoCapture(int(src_arg), cv2.CAP_DSHOW)
                if not self._cap.isOpened():
                    self._cap = cv2.VideoCapture(int(src_arg))
            else:
                self._cap = cv2.VideoCapture(str(src_arg))

            if not self._cap.isOpened():
                logger.warning("Failed to open video source: %s", src_arg)
                return False

            self._raw_frame_counter = 0
            return True
        except Exception as exc:
            logger.error("Exception opening video source %s: %s", src_arg, exc)
            return False

    def is_opened(self) -> bool:
        """Check if capture stream is currently open."""
        return self._cap is not None and self._cap.isOpened()

    def read_frame(self) -> Tuple[bool, Optional[np.ndarray]]:
        """Read and resize the next frame from video stream, honoring frame_skip setting.

        Returns:
            Tuple[bool, Optional[np.ndarray]]: (success_flag, bgr_frame)
        """
        if not self.is_opened():
            return False, None

        # Handle frame skipping for CPU efficiency on lower-tier hardware
        skip_remaining = self.frame_skip
        while skip_remaining > 0:
            if not self._cap.grab():
                return False, None
            self._raw_frame_counter += 1
            skip_remaining -= 1

        ret, frame = self._cap.read()
        self._raw_frame_counter += 1
        if not ret or frame is None:
            return False, None

        h, w = frame.shape[:2]
        if w != self.target_width or h != self.target_height:
            frame = cv2.resize(
                frame,
                (self.target_width, self.target_height),
                interpolation=cv2.INTER_AREA,
            )

        return True, frame

    def get_properties(self) -> Dict[str, Any]:
        """Retrieve video stream metadata.

        Returns:
            Dict[str, Any]: Dimensions, FPS, and total frames count.
        """
        if not self.is_opened():
            return {"opened": False, "is_live": self.is_live, "total_frames": 0, "frame_count": 0}

        fps = self._cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT)) if not self.is_live else -1
        width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        return {
            "opened": True,
            "is_live": self.is_live,
            "fps": fps if fps > 0 else 15.0,
            "total_frames": total_frames,
            "frame_count": total_frames,  # Provide both keys for robust compatibility
            "width": width,
            "height": height,
            "frame_skip": self.frame_skip,
        }

    def release(self) -> None:
        """Release underlying OpenCV VideoCapture resources."""
        if self._cap is not None:
            self._cap.release()
            self._cap = None
            logger.debug("Released video source: %s", self.source)

    def __enter__(self) -> "VideoSource":
        self.open()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.release()


def annotate_frame(
    frame: np.ndarray,
    tracking_result: TrackingFrameResult,
    low_light: bool = False,
    is_blurred: bool = False,
    show_confidence: bool = True,
) -> np.ndarray:
    """Draw bounding boxes, participant track IDs, and diagnostic alerts onto a copy of the frame.

    Args:
        frame: Original BGR frame.
        tracking_result: Frame tracking output from AnonymousFaceTracker.
        low_light: If True, draws a subtle lighting warning banner.
        is_blurred: If True, draws a subtle blur warning banner.
        show_confidence: If True, prints detection confidence percentage.

    Returns:
        np.ndarray: Annotated BGR frame for preview.
    """
    canvas = frame.copy()

    for track in tracking_result.all_tracks:
        if track.status == "inactive":
            continue

        bbox = track.bbox
        x, y, w, h = bbox.x, bbox.y, bbox.w, bbox.h

        # Color coding: Green for active, Amber/Orange for temporary_lost
        if track.status == "active":
            color = (40, 180, 50)  # BGR green
            label_text = f"ID #{track.track_id}"
            if show_confidence and track.confidence > 0:
                label_text += f" ({int(track.confidence * 100)}%)"
        else:
            color = (30, 160, 240)  # BGR amber/orange
            label_text = f"ID #{track.track_id} (Lost)"

        cv2.rectangle(canvas, (x, y), (x + w, y + h), color, 2)

        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.5
        font_thickness = 1
        (tw, th), baseline = cv2.getTextSize(label_text, font, font_scale, font_thickness)

        label_y1 = max(0, y - th - 8)
        label_y2 = y
        cv2.rectangle(
            canvas,
            (x, label_y1),
            (x + tw + 8, label_y2),
            color,
            -1,
        )

        cv2.putText(
            canvas,
            label_text,
            (x + 4, y - 4),
            font,
            font_scale,
            (255, 255, 255),
            font_thickness,
            cv2.LINE_AA,
        )

    # Diagnostic alert badges
    banner_y = 10
    if low_light:
        cv2.rectangle(canvas, (10, banner_y), (220, banner_y + 26), (20, 20, 20), -1)
        cv2.rectangle(canvas, (10, banner_y), (220, banner_y + 26), (0, 180, 255), 1)
        cv2.putText(
            canvas,
            "Low Lighting Detected",
            (18, banner_y + 18),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (0, 220, 255),
            1,
            cv2.LINE_AA,
        )
        banner_y += 32

    if is_blurred:
        cv2.rectangle(canvas, (10, banner_y), (220, banner_y + 26), (20, 20, 20), -1)
        cv2.rectangle(canvas, (10, banner_y), (220, banner_y + 26), (0, 120, 255), 1)
        cv2.putText(
            canvas,
            "Focus Warning: Blur",
            (18, banner_y + 18),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (0, 140, 255),
            1,
            cv2.LINE_AA,
        )

    count_text = f"Participants: {tracking_result.active_count}"
    fw = canvas.shape[1]
    cv2.putText(
        canvas,
        count_text,
        (fw - 160, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        canvas,
        count_text,
        (fw - 160, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (40, 180, 50),
        1,
        cv2.LINE_AA,
    )

    return canvas
