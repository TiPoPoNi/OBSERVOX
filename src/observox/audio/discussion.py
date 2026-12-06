"""Classroom discussion activity, aggregate speech statistics, and turn-taking opportunities.

Aggregates acoustic speech intervals to distinguish interactive classroom dialogue
from continuous monologue or quiet study. Never attempts speaker identification
or biometric profiling.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import numpy as np

from observox.audio.vad import SpeechSegment, VoiceActivityDetector


@dataclass
class DiscussionActivityReport:
    """Aggregate classroom discussion and speech activity summary."""

    total_duration_seconds: float
    total_speech_duration: float
    total_silence_duration: float
    speech_ratio: float
    silence_ratio: float
    speech_segments_count: int
    turn_taking_opportunities: int
    discussion_density_score: float
    acoustic_trend: str
    speech_segments: List[SpeechSegment] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert report to dictionary."""
        return {
            "total_duration_seconds": round(self.total_duration_seconds, 2),
            "total_speech_duration": round(self.total_speech_duration, 2),
            "total_silence_duration": round(self.total_silence_duration, 2),
            "speech_ratio": round(self.speech_ratio, 1),
            "silence_ratio": round(self.silence_ratio, 1),
            "speech_segments_count": self.speech_segments_count,
            "turn_taking_opportunities": self.turn_taking_opportunities,
            "discussion_density_score": round(self.discussion_density_score, 1),
            "acoustic_trend": self.acoustic_trend,
            "speech_segments": [s.to_dict() for s in self.speech_segments],
        }


class DiscussionActivityAnalyzer:
    """Analyzes speech bursts and turn-taking opportunities across a classroom session."""

    def __init__(
        self,
        sample_rate: int = 16000,
        min_turn_pause_seconds: float = 0.3,
        max_turn_pause_seconds: float = 2.5,
    ) -> None:
        """Initialize discussion activity analyzer.

        Args:
            sample_rate: Audio sample rate in Hz.
            min_turn_pause_seconds: Minimum pause between speech bursts suggesting speaker alternation.
            max_turn_pause_seconds: Maximum pause between speech bursts considered conversational.
        """
        self.sample_rate = sample_rate
        self.min_turn_pause = min_turn_pause_seconds
        self.max_turn_pause = max_turn_pause_seconds
        self.vad = VoiceActivityDetector(sample_rate=sample_rate)

    def analyze_discussion(
        self,
        audio: np.ndarray,
        duration_seconds: Optional[float] = None,
    ) -> DiscussionActivityReport:
        """Analyze classroom audio signal for speech distribution and conversational turn opportunities.

        Args:
            audio: 1D mono audio array.
            duration_seconds: Optional known duration in seconds.

        Returns:
            DiscussionActivityReport: Summary of speech dynamics and discussion indicators.
        """
        total_dur = duration_seconds or (len(audio) / self.sample_rate if len(audio) > 0 else 0.0)
        if total_dur <= 0.0 or audio is None or len(audio) == 0:
            return DiscussionActivityReport(
                total_duration_seconds=0.0,
                total_speech_duration=0.0,
                total_silence_duration=0.0,
                speech_ratio=0.0,
                silence_ratio=100.0,
                speech_segments_count=0,
                turn_taking_opportunities=0,
                discussion_density_score=0.0,
                acoustic_trend="silent",
                speech_segments=[],
            )

        # 1. Extract discrete speech segments using VAD
        segments = self.vad.extract_speech_segments(audio)
        speech_dur = sum(s.duration for s in segments)
        speech_ratio = min(100.0, (speech_dur / total_dur) * 100.0)
        silence_dur = max(0.0, total_dur - speech_dur)
        silence_ratio = max(0.0, 100.0 - speech_ratio)

        # 2. Count approximate turn-taking opportunities
        # (Consecutive speech segments separated by 0.3s to 2.5s conversational pauses)
        turn_count = 0
        for i in range(len(segments) - 1):
            pause = segments[i + 1].start_time - segments[i].end_time
            if self.min_turn_pause <= pause <= self.max_turn_pause:
                turn_count += 1

        # 3. Calculate 0-100 discussion density score
        # High when multiple speech bursts and turns occur relative to duration
        expected_turns_per_minute = 6.0
        minutes = max(0.1, total_dur / 60.0)
        turn_rate = turn_count / minutes
        turn_score = min(50.0, (turn_rate / expected_turns_per_minute) * 50.0)

        # Balanced speech ratio contribution (optimal interactive zone: 40% - 80%)
        if 40.0 <= speech_ratio <= 80.0:
            ratio_score = 50.0
        elif speech_ratio < 40.0:
            ratio_score = (speech_ratio / 40.0) * 50.0
        else:
            ratio_score = max(20.0, 50.0 - (speech_ratio - 80.0) * 1.5)

        discussion_score = min(100.0, turn_score + ratio_score)

        # 4. Classify classroom acoustic trend
        if speech_ratio < 10.0:
            trend = "quiet_study"
        elif turn_count >= 1 and speech_ratio >= 30.0:
            trend = "interactive_discussion"
        elif speech_ratio > 70.0 and turn_count == 0:
            trend = "teacher_monologue"
        elif speech_ratio >= 30.0:
            trend = "ambient_lecture"
        else:
            trend = "quiet_study"

        return DiscussionActivityReport(
            total_duration_seconds=total_dur,
            total_speech_duration=speech_dur,
            total_silence_duration=silence_dur,
            speech_ratio=speech_ratio,
            silence_ratio=silence_ratio,
            speech_segments_count=len(segments),
            turn_taking_opportunities=turn_count,
            discussion_density_score=discussion_score,
            acoustic_trend=trend,
            speech_segments=segments,
        )
