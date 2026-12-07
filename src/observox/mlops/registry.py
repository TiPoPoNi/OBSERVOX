"""Model Registry and Semantic Versioning Subsystem for OBSERVOX.

Provides enterprise-grade model artifact governance, cryptographic SHA-256 integrity
verification, stage lifecycle management (Development -> Staging -> Production -> Archived),
and audit trail tracking.
"""

from __future__ import annotations

import datetime
import enum
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Union


class ModelStage(str, enum.Enum):
    DEVELOPMENT = "Development"
    STAGING = "Staging"
    PRODUCTION = "Production"
    ARCHIVED = "Archived"


class ModelArtifact:
    """Represents a registered, versioned machine learning model asset."""

    def __init__(
        self,
        model_name: str,
        version: str,
        stage: ModelStage,
        sha256: str,
        registered_at: str,
        artifact_filename: str,
        metrics: Optional[Dict[str, float]] = None,
        params: Optional[Dict[str, Any]] = None,
        feature_schema_version: str = "1.0.0",
        description: str = "",
    ) -> None:
        self.model_name = model_name
        self.version = version
        self.stage = stage
        self.sha256 = sha256
        self.registered_at = registered_at
        self.artifact_filename = artifact_filename
        self.metrics = metrics or {}
        self.params = params or {}
        self.feature_schema_version = feature_schema_version
        self.description = description

    def to_dict(self) -> Dict[str, Any]:
        return {
            "model_name": self.model_name,
            "version": self.version,
            "stage": self.stage.value,
            "sha256": self.sha256,
            "registered_at": self.registered_at,
            "artifact_filename": self.artifact_filename,
            "metrics": self.metrics,
            "params": self.params,
            "feature_schema_version": self.feature_schema_version,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> ModelArtifact:
        return cls(
            model_name=data["model_name"],
            version=data["version"],
            stage=ModelStage(data.get("stage", "Development")),
            sha256=data["sha256"],
            registered_at=data["registered_at"],
            artifact_filename=data["artifact_filename"],
            metrics=data.get("metrics", {}),
            params=data.get("params", {}),
            feature_schema_version=data.get("feature_schema_version", "1.0.0"),
            description=data.get("description", ""),
        )


class ModelRegistry:
    """Persistent model registry managing versioned artifacts and stage transitions."""

    def __init__(self, registry_dir: Union[str, Path] = "model_registry") -> None:
        self.registry_dir = Path(registry_dir)
        self.registry_dir.mkdir(parents=True, exist_ok=True)
        self.manifest_file = self.registry_dir / "manifest.json"
        self._models: Dict[str, Dict[str, ModelArtifact]] = {}
        self._load_manifest()

    def _compute_sha256(self, file_path: Path) -> str:
        """Compute SHA-256 digest of a file."""
        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                sha256.update(chunk)
        return sha256.hexdigest()

    def _load_manifest(self) -> None:
        """Load registered models from manifest.json."""
        if not self.manifest_file.exists():
            return
        try:
            with open(self.manifest_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            for m_name, versions in data.items():
                self._models[m_name] = {}
                for v_str, v_data in versions.items():
                    self._models[m_name][v_str] = ModelArtifact.from_dict(v_data)
        except Exception:
            self._models = {}

    def _save_manifest(self) -> None:
        """Persist registry manifest to disk atomically."""
        data = {
            m_name: {v_str: art.to_dict() for v_str, art in versions.items()}
            for m_name, versions in self._models.items()
        }
        tmp_file = self.manifest_file.with_suffix(".tmp")
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        tmp_file.replace(self.manifest_file)

    def register_model(
        self,
        name: str,
        version: str,
        model_file_path: Union[str, Path],
        metrics: Optional[Dict[str, float]] = None,
        params: Optional[Dict[str, Any]] = None,
        feature_schema_version: str = "1.0.0",
        stage: ModelStage = ModelStage.DEVELOPMENT,
        description: str = "",
    ) -> ModelArtifact:
        """Register a new model version into the registry with SHA-256 checksum."""
        src_path = Path(model_file_path)
        if not src_path.exists():
            raise FileNotFoundError(f"Model file does not exist: {src_path}")

        # Destination: registry_dir / name / version / filename
        dest_dir = self.registry_dir / name / version
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_file = dest_dir / src_path.name
        if src_path.resolve() != dest_file.resolve():
            shutil.copy2(src_path, dest_file)

        sha256 = self._compute_sha256(dest_file)
        now_str = datetime.datetime.now(datetime.timezone.utc).isoformat()

        artifact = ModelArtifact(
            model_name=name,
            version=version,
            stage=stage,
            sha256=sha256,
            registered_at=now_str,
            artifact_filename=src_path.name,
            metrics=metrics,
            params=params,
            feature_schema_version=feature_schema_version,
            description=description,
        )

        if name not in self._models:
            self._models[name] = {}

        # If registering directly as Production, demote existing production
        if stage == ModelStage.PRODUCTION:
            for art in self._models[name].values():
                if art.stage == ModelStage.PRODUCTION:
                    art.stage = ModelStage.ARCHIVED

        self._models[name][version] = artifact
        self._save_manifest()
        return artifact

    def transition_stage(self, name: str, version: str, new_stage: ModelStage) -> ModelArtifact:
        """Transition a model version to a new lifecycle stage."""
        if name not in self._models or version not in self._models[name]:
            raise KeyError(f"Model {name} version {version} not found in registry.")

        target_artifact = self._models[name][version]

        # If moving to Production, archive any existing Production model of the same name
        if new_stage == ModelStage.PRODUCTION:
            for art in self._models[name].values():
                if art.stage == ModelStage.PRODUCTION and art.version != version:
                    art.stage = ModelStage.ARCHIVED

        target_artifact.stage = new_stage
        self._save_manifest()
        return target_artifact

    def get_model(self, name: str, version: str) -> Optional[ModelArtifact]:
        """Retrieve metadata for a specific model version."""
        return self._models.get(name, {}).get(version)

    def get_production_model(self, name: str) -> Optional[ModelArtifact]:
        """Retrieve the currently designated production model artifact."""
        if name not in self._models:
            return None
        for art in self._models[name].values():
            if art.stage == ModelStage.PRODUCTION:
                return art
        return None

    def get_artifact_path(self, name: str, version: str) -> Path:
        """Get absolute path to a registered model artifact."""
        artifact = self.get_model(name, version)
        if not artifact:
            raise KeyError(f"Model {name} version {version} not found.")
        return self.registry_dir / name / version / artifact.artifact_filename

    def verify_integrity(self, name: str, version: str) -> bool:
        """Cryptographically verify model file against stored SHA-256 digest."""
        artifact = self.get_model(name, version)
        if not artifact:
            return False
        file_path = self.get_artifact_path(name, version)
        if not file_path.exists():
            return False
        current_sha = self._compute_sha256(file_path)
        return current_sha == artifact.sha256

    def list_models(self, name: Optional[str] = None) -> List[ModelArtifact]:
        """List all models or all versions of a specific model."""
        if name:
            return list(self._models.get(name, {}).values())
        all_artifacts: List[ModelArtifact] = []
        for v_dict in self._models.values():
            all_artifacts.extend(v_dict.values())
        return all_artifacts


_global_registry: Optional[ModelRegistry] = None


def get_registry(registry_dir: Union[str, Path] = "model_registry") -> ModelRegistry:
    """Singleton provider for model registry."""
    global _global_registry
    if _global_registry is None:
        _global_registry = ModelRegistry(registry_dir=registry_dir)
    return _global_registry

