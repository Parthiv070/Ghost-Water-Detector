# Models Directory

Drop the following trained artifacts here:

- `anomaly_detector.pkl` — binary classifier (anomaly vs normal)
- `type_classifier.pkl` — multiclass Random Forest (burst / seepage / illegal_tap)
- `scaler.pkl` — `StandardScaler` fit on training features
- `baseline_stats.pkl` — EWMA baseline (optional; otherwise recomputed from data)
- `model_metadata.json` — optional, e.g. `{"version": "1.0", "scaler_version": "1.0"}`

Expected feature order (see `app/ml/feature_extractor.py`):

```
pressure_value, baseline_pressure, z_score, pressure_rate_of_change,
severity_score, hour, expected_pressure, cross_sensor_correlation
```

If any `.pkl` is missing, the system falls back to heuristic classification
based on the anomaly-detection hint (burst vs seepage via rate-of-change).
