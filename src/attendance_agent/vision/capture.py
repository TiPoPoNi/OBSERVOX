"""Video frame capture and annotation module.

Backward-compatibility shim re-exporting from observox.vision.capture.
"""

from __future__ import annotations

from observox.vision.capture import VideoSource, annotate_frame

__all__ = ["VideoSource", "annotate_frame"]
