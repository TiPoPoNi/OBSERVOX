"""Core domain protocols and abstract interface definitions.

Defines decoupled contracts for vision detectors, anonymous trackers,
audio analyzers, multimodal fusion engines, and recommendation agents.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Protocol, Tuple, runtime_checkable
import numpy as np

from observox.core.schemas.attendance import (
    ParticipantAttendanceSummary,
    SessionAttendanceSummary,
)
from observox.core.schemas.audio import AudioAnalysisReport, WindowAudioMetric
from observox.core.schemas.fusion import (
    SessionActivityReport,
    SynchronizedWindow,
    WindowActivityScore,
)
from observox.core.schemas.recommendation import Recommendation
from observox.core.schemas.vision import (
    RawDetection,
    TrackedParticipant,
    TrackingFrameResult,
)


@runtime_checkable
class IFaceDetector(Protocol):
    """Protocol for offline face detection without biometric embeddings."""

    def detect_faces(
        self,
        frame: np.ndarray,
        timestamp: float = 0.0,
    ) -> Tuple[List[RawDetection], Dict[str, Any]]:
        """Process an image frame and return bounding-box detections and metadata."""
        ...

    def close(self) -> None:
        """Release underlying detector model resources."""
        ...


@runtime_checkable
class IFaceTracker(Protocol):
    """Protocol for anonymous spatial face tracking across consecutive frames."""

    def update(
        self,
        detections: List[RawDetection],
        timestamp: float,
    ) -> TrackingFrameResult:
        """Associate detections with ongoing tracks using spatial overlap."""
        ...

    def get_tracks(self) -> List[TrackedParticipant]:
        """Retrieve all currently active and managed tracks."""
        ...

    def reset(self) -> None:
        """Reset internal tracking state and counters."""
        ...


@runtime_checkable
class IAttendanceEngine(Protocol):
    """Protocol for presence-based sustained attendance calculations."""

    def evaluate_track(
        self,
        track_id: int,
        timestamps: List[float],
        session_duration_seconds: float,
        roster_name: Optional[str] = None,
        student_id: Optional[str] = None,
        notes: Optional[str] = None,
        is_in_progress: bool = False,
    ) -> ParticipantAttendanceSummary:
        """Evaluate attendance for an individual participant track."""
        ...

    def evaluate_session(
        self,
        session_id: str,
        title: str,
        session_duration_seconds: float,
        track_events: Dict[int, List[float]],
        roster_mappings: Optional[Dict[int, Dict[str, str]]] = None,
        is_in_progress: bool = False,
    ) -> SessionAttendanceSummary:
        """Evaluate attendance across all participants in a session."""
        ...


@runtime_checkable
class IAudioAnalyzer(Protocol):
    """Protocol for acoustic signal processing and activity detection."""

    def analyze_window(
        self,
        samples: np.ndarray,
        window_start: float,
        window_end: float,
        window_idx: int,
    ) -> WindowAudioMetric:
        """Analyze a single slice of audio samples."""
        ...

    def analyze_audio_signal(
        self,
        signal: np.ndarray,
        sample_rate: Optional[int] = None,
        start_offset: float = 0.0,
    ) -> AudioAnalysisReport:
        """Analyze a continuous audio signal by slicing into time windows."""
        ...


@runtime_checkable
class IMultimodalSynchronizer(Protocol):
    """Protocol for cross-modal timeline synchronization."""

    def synchronize_streams(
        self,
        session_duration_seconds: float,
        tracking_events: List[Dict[str, Any]],
        audio_metrics: List[Dict[str, Any]],
        start_offset: float = 0.0,
    ) -> List[SynchronizedWindow]:
        """Align vision events and audio metrics into synchronized time windows."""
        ...


@runtime_checkable
class IFusionEngine(Protocol):
    """Protocol for multimodal activity proxy scoring and explainability."""

    def score_window(self, window: SynchronizedWindow) -> WindowActivityScore:
        """Calculate explainable activity score for a single synchronized window."""
        ...

    def score_session(
        self,
        windows: List[SynchronizedWindow],
    ) -> SessionActivityReport:
        """Score an entire timeline of synchronized windows."""
        ...


@runtime_checkable
class IRecommendationEngine(Protocol):
    """Protocol for rule-based pedagogical decision support."""

    def evaluate_window(
        self,
        session_id: str,
        current_window: WindowActivityScore,
        history: List[WindowActivityScore],
    ) -> List[Recommendation]:
        """Evaluate rules against the latest window with anti-fatigue cooldowns."""
        ...

    def evaluate_timeline(
        self,
        session_id: str,
        timeline: List[WindowActivityScore],
    ) -> List[Recommendation]:
        """Evaluate rules across an entire timeline."""
        ...

