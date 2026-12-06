"""Face detection wrapper module.

Backward-compatibility shim re-exporting from observox.vision.detector.
"""

from __future__ import annotations

from observox.vision.detector import FaceBoundingBox, RawDetection, FaceDetectorWrapper

__all__ = ["FaceBoundingBox", "RawDetection", "FaceDetectorWrapper"]
