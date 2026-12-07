"""Dataset pipeline, session-based splitting, and synthetic data generation.

Implements strict session-level train/validation/test splitting to prevent data
leakage between adjacent temporal windows. Generates reproducible synthetic
multimodal classroom datasets for development and benchmarking.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold, GroupShuffleSplit

from observox.config.logging_config import get_logger
from observox.core.schemas.fusion import SynchronizedWindow
from observox.intelligence.feature_engineering import (
    MultimodalFeatureExtractor,
)

logger = get_logger("observox.intelligence.dataset")

ACTIVITY_PATTERN_CLASSES: List[str] = [
    "lecture_presentation",
    "interactive_discussion",
    "quiet_study_or_work",
    "break_or_transition",
    "empty_or_inactive",
]


@dataclass
class ClassroomSample:
    """An annotated multimodal observation window sample."""

    sample_id: str
    session_id: str
    window_index: int
    features: Dict[str, float]
    activity_pattern: str
    is_anomaly: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


class SessionSplitter:
    """Session-level dataset splitter preventing temporal autocorrelation leakage."""

    def __init__(
        self,
        test_size: float = 0.20,
        val_size: float = 0.15,
        random_state: int = 42,
    ) -> None:
        self.test_size = test_size
        self.val_size = val_size
        self.random_state = random_state

    def split_sessions(
        self,
        df: pd.DataFrame,
        session_col: str = "session_id",
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Split dataset into train, validation, and test subsets strictly by session_id.

        Args:
            df: Input DataFrame containing session_col.
            session_col: Name of column containing session identifier.

        Returns:
            Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]: (train_df, val_df, test_df)
        """
        unique_sessions = df[session_col].unique()
        n_sessions = len(unique_sessions)
        if n_sessions < 3:
            raise ValueError(f"Need at least 3 unique sessions for train/val/test split, found {n_sessions}")

        # Step 1: Split out test sessions
        gss_test = GroupShuffleSplit(n_splits=1, test_size=self.test_size, random_state=self.random_state)
        train_val_idx, test_idx = next(gss_test.split(df, groups=df[session_col]))
        train_val_df = df.iloc[train_val_idx].copy()
        test_df = df.iloc[test_idx].copy()

        # Step 2: Split train and validation from remainder
        rel_val_size = self.val_size / (1.0 - self.test_size)
        gss_val = GroupShuffleSplit(n_splits=1, test_size=rel_val_size, random_state=self.random_state + 1)
        train_idx, val_idx = next(gss_val.split(train_val_df, groups=train_val_df[session_col]))
        train_df = train_val_df.iloc[train_idx].copy()
        val_df = train_val_df.iloc[val_idx].copy()

        # Verify zero session leakage
        train_sess = set(train_df[session_col])
        val_sess = set(val_df[session_col])
        test_sess = set(test_df[session_col])

        assert train_sess.isdisjoint(val_sess), "Leakage detected between train and validation sessions!"
        assert train_sess.isdisjoint(test_sess), "Leakage detected between train and test sessions!"
        assert val_sess.isdisjoint(test_sess), "Leakage detected between validation and test sessions!"

        logger.info(
            "Session split complete: Train (%d sessions, %d windows), Val (%d sessions, %d windows), Test (%d sessions, %d windows)",
            len(train_sess), len(train_df), len(val_sess), len(val_df), len(test_sess), len(test_df)
        )
        return train_df, val_df, test_df

    def get_group_kfold(self, n_splits: int = 5) -> GroupKFold:
        """Get GroupKFold cross-validator configured for session-based cross-validation."""
        return GroupKFold(n_splits=n_splits)


class SyntheticClassroomDatasetGenerator:
    """Generates synthetic multimodal classroom sessions with realistic multimodal distributions.

    Used strictly for software verification, unit testing, and ML pipeline development.
    Performance on synthetic data must NEVER be claimed as verified real-world classroom accuracy.
    """

    def __init__(self, random_seed: int = 42, seed: Optional[int] = None) -> None:
        effective_seed = seed if seed is not None else random_seed
        self.rng = np.random.RandomState(effective_seed)
        self.extractor = MultimodalFeatureExtractor()

    # Alias for method naming convenience
    def generate_dataset(self, num_sessions: int = 15, windows_per_session: int = 40) -> pd.DataFrame:
        """Alias for generate_full_dataset."""
        return self.generate_full_dataset(num_sessions=num_sessions, windows_per_session=windows_per_session)

    def generate_session(
        self,
        session_id: str,
        num_windows: int = 40,
        dominant_pattern: Optional[str] = None,
        anomaly_rate: float = 0.05,
    ) -> List[Tuple[SynchronizedWindow, str, bool]]:
        """Generate a sequence of synchronized windows for a single classroom session.

        Args:
            session_id: Unique session identifier.
            num_windows: Number of 5.0-second temporal windows.
            dominant_pattern: Optional primary activity pattern for the session.
            anomaly_rate: Fraction of windows subjected to sensor anomalies.

        Returns:
            List[Tuple[SynchronizedWindow, str, bool]]: Sequence of (window, pattern_label, is_anomaly).
        """
        # Select pattern sequence for the session
        patterns = dominant_pattern or self.rng.choice(
            ACTIVITY_PATTERN_CLASSES,
            p=[0.35, 0.25, 0.20, 0.15, 0.05],
        )

        windows_with_labels: List[Tuple[SynchronizedWindow, str, bool]] = []

        for i in range(num_windows):
            w_start = i * 5.0
            w_end = w_start + 5.0

            # Occasionally transition pattern mid-session
            if self.rng.rand() < 0.15:
                current_pattern = self.rng.choice(ACTIVITY_PATTERN_CLASSES)
            else:
                current_pattern = patterns

            is_anomaly = bool(self.rng.rand() < anomaly_rate)

            # Generate realistic features conditioned on pattern
            if is_anomaly:
                # Anomaly: corrupted audio clipping or sudden complete camera blur
                has_v = True
                has_a = True
                vis_pres = float(self.rng.uniform(0.1, 0.9))
                face_cnt = float(self.rng.uniform(1.0, 15.0))
                mov = float(self.rng.uniform(0.7, 1.0))  # Abnormal thrashing motion
                mean_conf = float(self.rng.uniform(0.1, 0.4))
                rms = float(self.rng.uniform(0.15, 0.35))  # Extreme acoustic blast
                zcr = float(self.rng.uniform(0.15, 0.30))
                aud_act = float(self.rng.uniform(0.8, 1.0))
                silence = 0.0
                snr = float(self.rng.uniform(1.0, 6.0))
                clip = float(self.rng.uniform(0.10, 0.30))  # Heavy clipping
                vad_conf = 0.40
                vis_qual = float(self.rng.uniform(0.1, 0.3))
            elif current_pattern == "lecture_presentation":
                has_v = True
                has_a = True
                vis_pres = float(np.clip(self.rng.normal(0.90, 0.04), 0.75, 1.0))
                face_cnt = float(np.clip(self.rng.normal(18.0, 2.0), 10.0, 25.0))
                mov = float(np.clip(self.rng.normal(0.15, 0.04), 0.02, 0.35))
                mean_conf = float(np.clip(self.rng.normal(0.92, 0.03), 0.80, 0.98))
                rms = float(np.clip(self.rng.normal(0.040, 0.008), 0.020, 0.070))
                zcr = float(np.clip(self.rng.normal(0.055, 0.010), 0.030, 0.090))
                aud_act = float(np.clip(self.rng.normal(0.75, 0.08), 0.50, 0.95))
                silence = 1.0 - aud_act
                snr = float(np.clip(self.rng.normal(22.0, 2.0), 16.0, 30.0))
                clip = 0.0
                vad_conf = 0.95
                vis_qual = 0.95
            elif current_pattern == "interactive_discussion":
                has_v = True
                has_a = True
                vis_pres = float(np.clip(self.rng.normal(0.88, 0.05), 0.70, 1.0))
                face_cnt = float(np.clip(self.rng.normal(17.0, 2.5), 10.0, 25.0))
                mov = float(np.clip(self.rng.normal(0.40, 0.08), 0.20, 0.70))
                mean_conf = float(np.clip(self.rng.normal(0.90, 0.04), 0.78, 0.98))
                rms = float(np.clip(self.rng.normal(0.055, 0.012), 0.030, 0.100))
                zcr = float(np.clip(self.rng.normal(0.065, 0.012), 0.040, 0.110))
                aud_act = float(np.clip(self.rng.normal(0.85, 0.06), 0.65, 1.0))
                silence = 1.0 - aud_act
                snr = float(np.clip(self.rng.normal(20.0, 2.5), 14.0, 28.0))
                clip = 0.0
                vad_conf = 0.96
                vis_qual = 0.92
            elif current_pattern == "quiet_study_or_work":
                has_v = True
                has_a = True
                vis_pres = float(np.clip(self.rng.normal(0.92, 0.03), 0.80, 1.0))
                face_cnt = float(np.clip(self.rng.normal(19.0, 1.5), 12.0, 25.0))
                mov = float(np.clip(self.rng.normal(0.08, 0.02), 0.01, 0.18))
                mean_conf = float(np.clip(self.rng.normal(0.94, 0.02), 0.85, 0.99))
                rms = float(np.clip(self.rng.normal(0.003, 0.001), 0.001, 0.008))
                zcr = float(np.clip(self.rng.normal(0.010, 0.004), 0.002, 0.025))
                aud_act = float(np.clip(self.rng.normal(0.05, 0.03), 0.0, 0.15))
                silence = 1.0 - aud_act
                snr = float(np.clip(self.rng.normal(24.0, 2.0), 18.0, 30.0))
                clip = 0.0
                vad_conf = 0.98
                vis_qual = 0.97
            elif current_pattern == "break_or_transition":
                has_v = True
                has_a = True
                vis_pres = float(np.clip(self.rng.normal(0.45, 0.12), 0.10, 0.75))
                face_cnt = float(np.clip(self.rng.normal(7.0, 3.0), 1.0, 15.0))
                mov = float(np.clip(self.rng.normal(0.60, 0.12), 0.30, 0.95))
                mean_conf = float(np.clip(self.rng.normal(0.85, 0.06), 0.65, 0.95))
                rms = float(np.clip(self.rng.normal(0.035, 0.010), 0.015, 0.065))
                zcr = float(np.clip(self.rng.normal(0.045, 0.010), 0.020, 0.080))
                aud_act = float(np.clip(self.rng.normal(0.45, 0.15), 0.10, 0.80))
                silence = 1.0 - aud_act
                snr = float(np.clip(self.rng.normal(18.0, 3.0), 12.0, 26.0))
                clip = 0.0
                vad_conf = 0.90
                vis_qual = 0.88
            else:  # empty_or_inactive
                has_v = False
                has_a = True
                vis_pres = 0.0
                face_cnt = 0.0
                mov = 0.0
                mean_conf = 0.0
                rms = float(np.clip(self.rng.normal(0.002, 0.001), 0.0005, 0.005))
                zcr = float(np.clip(self.rng.normal(0.008, 0.003), 0.001, 0.018))
                aud_act = 0.0
                silence = 1.0
                snr = 25.0
                clip = 0.0
                vad_conf = 1.0
                vis_qual = 0.0

            win = SynchronizedWindow(
                window_index=i + 1,
                window_start=w_start,
                window_end=w_end,
                has_visual_data=has_v,
                face_count=face_cnt,
                visual_presence_ratio=vis_pres,
                movement_distance=mov * 40.0,
                movement_level=mov,
                mean_detection_confidence=mean_conf,
                frame_count=75 if has_v else 0,
                has_audio_data=has_a,
                rms_energy=rms,
                zero_crossing_rate=zcr,
                audio_activity_ratio=aud_act,
                silence_ratio=silence,
                noise_level="low" if snr >= 15.0 else "high",
                track_continuity=0.95 if has_v else 0.0,
                visual_quality_score=vis_qual,
                audio_snr_db=snr,
                audio_clipping_ratio=clip,
                vad_speech_confidence=vad_conf,
            )
            windows_with_labels.append((win, current_pattern, is_anomaly))

        return windows_with_labels

    def generate_full_dataset(
        self,
        num_sessions: int = 15,
        windows_per_session: int = 40,
    ) -> pd.DataFrame:
        """Generate a complete multi-session dataset formatted as a DataFrame.

        Args:
            num_sessions: Number of independent classroom sessions to generate.
            windows_per_session: Number of windows per session.

        Returns:
            pd.DataFrame: Complete dataset with session_id, window_index, features, and target labels.
        """
        all_rows: List[Dict[str, Any]] = []

        for s_idx in range(num_sessions):
            sess_id = f"session_{s_idx + 1:03d}"
            sess_windows = self.generate_session(sess_id, num_windows=windows_per_session)

            raw_wins = [w for w, _, _ in sess_windows]
            feat_df = self.extractor.extract_from_session_sequence(raw_wins)

            for w_idx, (win, pattern, is_anomaly) in enumerate(sess_windows):
                row: Dict[str, Any] = {str(k): v for k, v in feat_df.iloc[w_idx].to_dict().items()}
                row["session_id"] = sess_id
                row["window_index"] = win.window_index
                row["window_start"] = win.window_start
                row["window_end"] = win.window_end
                row["target_pattern"] = pattern
                row["is_anomaly"] = int(is_anomaly)
                all_rows.append(row)

        df = pd.DataFrame(all_rows)
        logger.info("Generated synthetic dataset: %d rows across %d sessions", len(df), num_sessions)
        return df

