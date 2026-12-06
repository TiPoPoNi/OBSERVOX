"""Temporal synchronization module for visual and acoustic feature streams.

Backward-compatibility shim re-exporting from observox.fusion.synchronizer.
"""

from __future__ import annotations

from observox.fusion.synchronizer import SynchronizedWindow, MultimodalSynchronizer

__all__ = ["SynchronizedWindow", "MultimodalSynchronizer"]
