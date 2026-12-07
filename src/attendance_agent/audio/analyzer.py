"""Acoustic feature extraction and noise analysis module.

Backward-compatibility shim re-exporting from observox.audio.analyzer.
"""

from __future__ import annotations

from observox.audio.analyzer import WindowAudioMetric, AudioAnalysisReport, AudioAnalyzer

__all__ = ["WindowAudioMetric", "AudioAnalysisReport", "AudioAnalyzer"]
