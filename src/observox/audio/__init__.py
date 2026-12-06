"""Audio processing, Voice Activity Detection, and acoustic feature extraction package."""

from observox.audio.analyzer import AudioAnalyzer
from observox.audio.capture import (
    AudioSourceLoader,
    MicrophoneCapture,
    extract_audio_from_video,
)
from observox.audio.discussion import (
    DiscussionActivityAnalyzer,
    DiscussionActivityReport,
)
from observox.audio.features import (
    classify_noise_level,
    compute_acoustic_variability,
    compute_mfcc,
    compute_rms,
    compute_spectral_centroid,
    compute_spectral_rolloff,
    compute_zcr,
    extract_comprehensive_features,
)
from observox.audio.preprocessing import (
    convert_to_mono,
    detect_clipping,
    estimate_noise_floor,
    frame_audio,
    resample_audio,
    sanitize_audio,
    validate_audio_format,
)
from observox.audio.quality import (
    AudioQualityAssessor,
    AudioQualityReport,
)
from observox.audio.vad import (
    SpeechSegment,
    VoiceActivityDetector,
    is_active_speech,
    is_silence_interval,
)

__all__ = [
    "AudioAnalyzer",
    "AudioQualityAssessor",
    "AudioQualityReport",
    "AudioSourceLoader",
    "DiscussionActivityAnalyzer",
    "DiscussionActivityReport",
    "MicrophoneCapture",
    "SpeechSegment",
    "VoiceActivityDetector",
    "classify_noise_level",
    "compute_acoustic_variability",
    "compute_mfcc",
    "compute_rms",
    "compute_spectral_centroid",
    "compute_spectral_rolloff",
    "compute_zcr",
    "convert_to_mono",
    "detect_clipping",
    "estimate_noise_floor",
    "extract_audio_from_video",
    "extract_comprehensive_features",
    "frame_audio",
    "is_active_speech",
    "is_silence_interval",
    "resample_audio",
    "sanitize_audio",
    "validate_audio_format",
]
