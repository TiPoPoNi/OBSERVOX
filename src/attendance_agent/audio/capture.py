"""Audio capture, loading, and extraction module.

Backward-compatibility shim re-exporting from observox.audio.capture and preprocessing.
"""

from __future__ import annotations

from observox.audio.preprocessing import convert_to_mono
from observox.audio.capture import AudioSourceLoader, MicrophoneCapture, extract_audio_from_video

__all__ = [
    "convert_to_mono",
    "AudioSourceLoader",
    "MicrophoneCapture",
    "extract_audio_from_video",
]
