import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any
import joblib
from ..config import settings
from ..utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class LoadedModels:
    anomaly_detector: Any | None
    type_classifier: Any | None
    scaler: Any | None
    baseline_stats: Any | None
    metadata: dict[str, Any]


_models: LoadedModels | None = None


def _safe_load(path: Path):
    if not path.exists():
        logger.warning("Model file missing: %s", path)
        return None
    try:
        return joblib.load(path)
    except Exception as e:
        logger.error("Failed to load %s: %s", path, e)
        return None


def load_models(force: bool = False) -> LoadedModels:
    global _models
    if _models is not None and not force:
        return _models

    model_dir = Path(settings.model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)

    metadata: dict[str, Any] = {}
    meta_path = model_dir / "model_metadata.json"
    if meta_path.exists():
        try:
            metadata = json.loads(meta_path.read_text())
        except Exception as e:
            logger.warning("Could not parse model_metadata.json: %s", e)

    models = LoadedModels(
        anomaly_detector=_safe_load(model_dir / "anomaly_detector.pkl"),
        type_classifier=_safe_load(model_dir / "type_classifier.pkl"),
        scaler=_safe_load(model_dir / "scaler.pkl"),
        baseline_stats=_safe_load(model_dir / "baseline_stats.pkl"),
        metadata=metadata,
    )

    expected_version = metadata.get("version")
    scaler_version = metadata.get("scaler_version")
    if expected_version and scaler_version and expected_version != scaler_version:
        logger.error("Model version mismatch: model=%s scaler=%s", expected_version, scaler_version)

    _models = models
    return models


def get_models() -> LoadedModels:
    if _models is None:
        return load_models()
    return _models
