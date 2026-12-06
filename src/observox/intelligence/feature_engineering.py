"""Reproducible multimodal feature engineering and preprocessing pipeline.

Extracts, normalizes, and versions feature representations from synchronized
classroom observation windows. Ensures strict consistency between training
and real-time inference environments.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

from observox.config.logging_config import get_logger
from observox.core.schemas.fusion import SynchronizedWindow

logger = get_logger("observox.intelligence.features")

FEATURE_SCHEMA_VERSION = "1.0.0"

FEATURE_NAMES: List[str] = [
    # Visual observations
    "vis_presence_ratio",
    "vis_face_count",
    "vis_movement_level",
    "vis_det_confidence",
    "vis_track_continuity",
    "vis_quality_score",
    "vis_frame_count",
    # Audio observations
    "aud_rms_energy",
    "aud_zero_crossing_rate",
    "aud_activity_ratio",
    "aud_silence_ratio",
    "aud_snr_db",
    "aud_clipping_ratio",
    "aud_vad_confidence",
    # Modality agreement & Cross-modal interactions
    "mod_agreement",
    "mod_vis_aud_interaction",
    "has_visual",
    "has_audio",
    # Temporal context & Activity dynamics
    "delta_vis_presence",
    "delta_aud_activity",
    "delta_movement",
    "rolling_mean_activity_3",
]


class MultimodalFeatureExtractor:
    """Extracts standardized, versioned numerical feature vectors from SynchronizedWindow objects."""

    def __init__(self, feature_schema_version: str = FEATURE_SCHEMA_VERSION) -> None:
        self.schema_version = feature_schema_version
        self.feature_names = list(FEATURE_NAMES)

    def extract_from_window(
        self,
        window: SynchronizedWindow,
        prev_window: Optional[SynchronizedWindow] = None,
        history: Optional[List[SynchronizedWindow]] = None,
    ) -> Dict[str, float]:
        """Extract a single feature dictionary from a synchronized window.

        Args:
            window: Current SynchronizedWindow instance.
            prev_window: Preceding window in the sequence (for delta features).
            history: Recent window history (for rolling statistics).

        Returns:
            Dict[str, float]: Key-value mapping for every feature in FEATURE_NAMES.
        """
        # 1. Visual Features
        has_v = 1.0 if window.has_visual_data else 0.0
        v_pres = float(window.visual_presence_ratio) if window.has_visual_data else 0.0
        v_faces = float(window.face_count) if window.has_visual_data else 0.0
        v_mov = float(window.movement_level) if window.has_visual_data else 0.0
        v_conf = float(window.mean_detection_confidence) if window.has_visual_data else 0.0
        v_cont = float(window.track_continuity) if window.has_visual_data else 0.0
        v_qual = float(window.visual_quality_score) if window.has_visual_data else 0.0
        v_frames = float(window.frame_count) if window.has_visual_data else 0.0

        # 2. Audio Features
        has_a = 1.0 if window.has_audio_data else 0.0
        a_rms = float(window.rms_energy) if window.has_audio_data else 0.0
        a_zcr = float(window.zero_crossing_rate) if window.has_audio_data else 0.0
        a_act = float(window.audio_activity_ratio) if window.has_audio_data else 0.0
        a_sil = float(window.silence_ratio) if window.has_audio_data else 0.0
        a_snr = float(window.audio_snr_db) if window.has_audio_data else 0.0
        a_clip = float(window.audio_clipping_ratio) if window.has_audio_data else 0.0
        a_vad = float(window.vad_speech_confidence) if window.has_audio_data else 0.0

        # 3. Cross-Modal Interactions
        agreement = 1.0 - abs(v_pres - a_act) if (has_v > 0 and has_a > 0) else 1.0
        interaction = v_pres * a_act

        # 4. Temporal Dynamics
        if prev_window is not None:
            prev_v = float(prev_window.visual_presence_ratio) if prev_window.has_visual_data else 0.0
            prev_a = float(prev_window.audio_activity_ratio) if prev_window.has_audio_data else 0.0
            prev_m = float(prev_window.movement_level) if prev_window.has_visual_data else 0.0
            d_pres = v_pres - prev_v
            d_act = a_act - prev_a
            d_mov = v_mov - prev_m
        else:
            d_pres = 0.0
            d_act = 0.0
            d_mov = 0.0

        # Rolling 3-window activity mean
        recent_windows = (history[-2:] if history else []) + [window]
        activities = []
        for w in recent_windows:
            w_v = float(w.visual_presence_ratio) if w.has_visual_data else 0.0
            w_a = float(w.audio_activity_ratio) if w.has_audio_data else 0.0
            activities.append(0.5 * (w_v + w_a))
        rolling_mean_act = float(np.mean(activities)) if activities else 0.5 * (v_pres + a_act)

        return {
            "vis_presence_ratio": v_pres,
            "vis_face_count": v_faces,
            "vis_movement_level": v_mov,
            "vis_det_confidence": v_conf,
            "vis_track_continuity": v_cont,
            "vis_quality_score": v_qual,
            "vis_frame_count": v_frames,
            "aud_rms_energy": a_rms,
            "aud_zero_crossing_rate": a_zcr,
            "aud_activity_ratio": a_act,
            "aud_silence_ratio": a_sil,
            "aud_snr_db": a_snr,
            "aud_clipping_ratio": a_clip,
            "aud_vad_confidence": a_vad,
            "mod_agreement": agreement,
            "mod_vis_aud_interaction": interaction,
            "has_visual": has_v,
            "has_audio": has_a,
            "delta_vis_presence": d_pres,
            "delta_aud_activity": d_act,
            "delta_movement": d_mov,
            "rolling_mean_activity_3": rolling_mean_act,
        }

    def extract_from_session_sequence(
        self,
        windows: List[SynchronizedWindow],
    ) -> pd.DataFrame:
        """Extract a structured DataFrame of features for an ordered sequence of windows.

        Args:
            windows: Chronologically ordered list of SynchronizedWindow instances.

        Returns:
            pd.DataFrame: Tabular dataset with columns matching FEATURE_NAMES.
        """
        rows: List[Dict[str, float]] = []
        history: List[SynchronizedWindow] = []

        for i, win in enumerate(windows):
            prev_win = windows[i - 1] if i > 0 else None
            feat_dict = self.extract_from_window(win, prev_window=prev_win, history=history)
            rows.append(feat_dict)
            history.append(win)

        df = pd.DataFrame(rows, columns=self.feature_names)
        return df


class MultimodalFeaturePipeline(BaseEstimator, TransformerMixin):
    """Scikit-Learn compatible transformer pipeline for imputation, validation, and scaling."""

    def __init__(
        self,
        schema_version: str = FEATURE_SCHEMA_VERSION,
        impute_strategy: str = "median",
    ) -> None:
        self.schema_version = schema_version
        self.impute_strategy = impute_strategy
        self.imputer = SimpleImputer(strategy=impute_strategy)
        self.scaler = StandardScaler()
        self.feature_names_in_: List[str] = list(FEATURE_NAMES)
        self.is_fitted_: bool = False

    def fit(self, X: Union[pd.DataFrame, np.ndarray], y: Any = None) -> "MultimodalFeaturePipeline":
        """Fit imputer and standard scaler on training feature matrix.

        Args:
            X: Input DataFrame or 2D array.
            y: Ignored (unsupervised transformer).

        Returns:
            self
        """
        if isinstance(X, pd.DataFrame):
            # Align columns strictly
            X_df = X.reindex(columns=self.feature_names_in_, fill_value=0.0)
            X_arr = X_df.to_numpy(dtype=np.float32)
        else:
            X_arr = np.asarray(X, dtype=np.float32)

        imputed = self.imputer.fit_transform(X_arr)
        self.scaler.fit(imputed)
        self.is_fitted_ = True
        return self

    def transform(self, X: Union[pd.DataFrame, np.ndarray]) -> np.ndarray:
        """Transform features through imputation and scaling.

        Args:
            X: Input DataFrame or array.

        Returns:
            np.ndarray: Preprocessed feature array with shape (N, num_features).
        """
        if not self.is_fitted_:
            raise RuntimeError("MultimodalFeaturePipeline must be fitted before calling transform().")

        if isinstance(X, pd.DataFrame):
            X_df = X.reindex(columns=self.feature_names_in_, fill_value=0.0)
            X_arr = X_df.to_numpy(dtype=np.float32)
        else:
            X_arr = np.asarray(X, dtype=np.float32)

        # Replace any inf or extreme values
        X_arr = np.nan_to_num(X_arr, nan=0.0, posinf=1e5, neginf=-1e5)
        imputed = self.imputer.transform(X_arr)
        scaled = self.scaler.transform(imputed)
        return scaled

    def save(self, filepath: Union[str, Path]) -> None:
        """Save fitted feature pipeline to disk using joblib."""
        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path)
        logger.info("Saved MultimodalFeaturePipeline to %s", path)

    @classmethod
    def load(cls, filepath: Union[str, Path]) -> "MultimodalFeaturePipeline":
        """Load fitted feature pipeline from disk."""
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(f"Feature pipeline file not found: {path}")
        pipeline = joblib.load(path)
        if not isinstance(pipeline, cls):
            raise TypeError(f"Loaded object is not a {cls.__name__}: {type(pipeline)}")
        logger.info("Loaded MultimodalFeaturePipeline from %s (schema v%s)", path, pipeline.schema_version)
        return pipeline

