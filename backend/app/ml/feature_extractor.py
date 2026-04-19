import numpy as np

FEATURE_ORDER = [
    "pressure_value",
    "baseline_pressure",
    "z_score",
    "pressure_rate_of_change",
    "severity_score",
    "hour",
    "expected_pressure",
    "cross_sensor_correlation",
]

HISTORICAL_MEDIANS = {
    "cross_sensor_correlation": 0.3,
    "expected_pressure": 3.5,
    "baseline_pressure": 3.5,
    "severity_score": 0.5,
    "z_score": 0.0,
    "pressure_rate_of_change": 0.0,
    "hour": 12.0,
    "pressure_value": 3.0,
}


def extract_features(features: dict, scaler=None) -> np.ndarray:
    row = []
    for name in FEATURE_ORDER:
        v = features.get(name)
        if v is None:
            v = HISTORICAL_MEDIANS.get(name, 0.0)
        try:
            row.append(float(v))
        except (TypeError, ValueError):
            row.append(HISTORICAL_MEDIANS.get(name, 0.0))
    X = np.array([row], dtype=float)
    if scaler is not None:
        try:
            X = scaler.transform(X)
        except Exception:
            pass
    return X
