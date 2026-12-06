"""Model Repository managing registered Machine Learning model metadata and versioning."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid

from observox.config.logging_config import get_logger
from observox.database.connection import get_current_iso_timestamp
from observox.database.repositories.base import BaseRepository

logger = get_logger("observox.database.repositories.model")


class ModelRepository(BaseRepository):
    """Repository managing Machine Learning model versioning and artifact metadata."""

    def register_model(
        self,
        model_name: str,
        model_type: str,
        version: str,
        hyperparameters: Optional[Dict[str, Any]] = None,
        metrics: Optional[Dict[str, Any]] = None,
        artifact_path: Optional[str] = None,
        is_active: bool = False,
        model_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Register or update a machine learning model metadata entry."""
        m_id = model_id or f"mdl-{uuid.uuid4().hex[:12]}"
        now = get_current_iso_timestamp()
        hp_json = json.dumps(hyperparameters or {})
        met_json = json.dumps(metrics or {})

        query = """
            INSERT INTO model_metadata (
                id, model_name, model_type, version, hyperparameters, metrics, artifact_path, is_active, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(model_name, version) DO UPDATE SET
                hyperparameters = excluded.hyperparameters,
                metrics = excluded.metrics,
                artifact_path = excluded.artifact_path,
                is_active = excluded.is_active;
        """
        params = (m_id, model_name, model_type, version, hp_json, met_json, artifact_path, 1 if is_active else 0, now)
        self.execute(query, params)

        logger.info("Registered model %s v%s (type=%s, active=%s)", model_name, version, model_type, is_active)
        return {
            "id": m_id,
            "model_name": model_name,
            "model_type": model_type,
            "version": version,
            "hyperparameters": hyperparameters or {},
            "metrics": metrics or {},
            "artifact_path": artifact_path,
            "is_active": is_active,
            "created_at": now,
        }

    def activate_model(self, model_name: str, version: str) -> bool:
        """Mark a specific model version as active for its model_type, deactivating others."""
        model = self.fetch_one(
            "SELECT * FROM model_metadata WHERE model_name = ? AND version = ?;",
            (model_name, version),
        )
        if not model:
            return False

        m_type = model["model_type"]
        # Deactivate previous active models of same type
        self.execute(
            "UPDATE model_metadata SET is_active = 0 WHERE model_type = ?;",
            (m_type,),
        )
        # Activate target
        self.execute(
            "UPDATE model_metadata SET is_active = 1 WHERE model_name = ? AND version = ?;",
            (model_name, version),
        )
        logger.info("Activated model %s v%s for type '%s'", model_name, version, m_type)
        return True

    def get_active_model(self, model_type: str) -> Optional[Dict[str, Any]]:
        """Retrieve the currently active model record for a specific model_type."""
        query = "SELECT * FROM model_metadata WHERE model_type = ? AND is_active = 1 LIMIT 1;"
        row = self.fetch_one(query, (model_type,))
        if row:
            for k in ("hyperparameters", "metrics"):
                if k in row and isinstance(row[k], str):
                    try:
                        row[k] = json.loads(row[k])
                    except Exception:
                        row[k] = {}
        return row

    def list_models(self, model_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """List registered models, optionally filtered by model_type."""
        if model_type:
            query = "SELECT * FROM model_metadata WHERE model_type = ? ORDER BY created_at DESC;"
            rows = self.fetch_all(query, (model_type,))
        else:
            query = "SELECT * FROM model_metadata ORDER BY created_at DESC;"
            rows = self.fetch_all(query)

        for r in rows:
            for k in ("hyperparameters", "metrics"):
                if k in r and isinstance(r[k], str):
                    try:
                        r[k] = json.loads(r[k])
                    except Exception:
                        r[k] = {}
        return rows

