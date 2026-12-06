"""Anonymous face tracking module.

Backward-compatibility shim re-exporting from observox.vision.tracker.
"""

from __future__ import annotations

from observox.vision.tracker import TrackedParticipant, TrackingFrameResult, AnonymousFaceTracker

__all__ = ["TrackedParticipant", "TrackingFrameResult", "AnonymousFaceTracker"]
