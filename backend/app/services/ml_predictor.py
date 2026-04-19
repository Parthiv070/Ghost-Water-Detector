"""
XGBoost NRW-type classifier wrapper.
Loads model + label encoder from app/ml and exposes predict_nrw_type.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from ..utils.logger import get_logger

logger = get_logger(__name__)

_MODEL_DIR = Path(__file__).resolve().parent.parent / "ml"
MODEL_PATH = _MODEL_DIR / "xgboost_nrw_model.pkl"
ENCODER_PATH = _MODEL_DIR / "label_encoder.pkl"

FEATURE_ORDER = [
    "latitude",
    "longitude",
    "pressure_diff",
    "flow_diff",
    "demand_factor",
    "is_peak_hour",
    "hour",
    "minute",
    "day_of_week",
]

_model: Any | None = None
_encoder: Any | None = None


def _load() -> tuple[Any, Any]:
    global _model, _encoder
    if _model is None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(f"Model file missing: {MODEL_PATH}")
        _model = joblib.load(MODEL_PATH)
    if _encoder is None:
        if not ENCODER_PATH.exists():
            raise FileNotFoundError(f"Encoder missing: {ENCODER_PATH}")
        _encoder = joblib.load(ENCODER_PATH)
    return _model, _encoder


def build_feature_vector(payload: dict) -> dict[str, float]:
    """Derive the 9 model features from a richer user payload."""
    ts = payload.get("timestamp")
    if isinstance(ts, str):
        try:
            ts_dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        except ValueError:
            ts_dt = datetime.utcnow()
    elif isinstance(ts, datetime):
        ts_dt = ts
    else:
        ts_dt = datetime.utcnow()

    hour = int(payload.get("hour", ts_dt.hour))
    minute = int(payload.get("minute", ts_dt.minute))
    day_of_week = int(payload.get("day_of_week", ts_dt.weekday()))

    pressure_bar = float(payload.get("pressure_bar", 0.0))
    flow_lpm = float(payload.get("flow_lpm", 0.0))
    expected_p = float(payload.get("expected_pressure_bar", pressure_bar))
    expected_f = float(payload.get("expected_flow_lpm", flow_lpm))

    pressure_diff = payload.get("pressure_diff")
    if pressure_diff is None:
        pressure_diff = pressure_bar - expected_p
    flow_diff = payload.get("flow_diff")
    if flow_diff is None:
        flow_diff = flow_lpm - expected_f

    is_peak_hour = payload.get("is_peak_hour")
    if is_peak_hour is None:
        is_peak_hour = 1 if (6 <= hour <= 9 or 18 <= hour <= 21) else 0

    demand_factor = payload.get("demand_factor")
    if demand_factor is None:
        demand_factor = 1.2 if is_peak_hour else 0.9

    return {
        "latitude": float(payload.get("latitude", 0.0)),
        "longitude": float(payload.get("longitude", 0.0)),
        "pressure_diff": float(pressure_diff),
        "flow_diff": float(flow_diff),
        "demand_factor": float(demand_factor),
        "is_peak_hour": int(is_peak_hour),
        "hour": hour,
        "minute": minute,
        "day_of_week": day_of_week,
    }


def predict_nrw_type(payload: dict) -> dict:
    """Run the XGBoost classifier and return nrw_type + confidence + probs."""
    model, encoder = _load()
    features = build_feature_vector(payload)
    X = np.array([[features[k] for k in FEATURE_ORDER]], dtype=float)

    proba = model.predict_proba(X)[0]
    top_idx = int(np.argmax(proba))
    nrw_type = str(encoder.inverse_transform([top_idx])[0])
    confidence = float(proba[top_idx])

    probabilities = {
        str(encoder.inverse_transform([i])[0]): float(p)
        for i, p in enumerate(proba)
    }

    return {
        "nrw_type": nrw_type,
        "confidence": confidence,
        "probabilities": probabilities,
        "features_used": features,
    }
