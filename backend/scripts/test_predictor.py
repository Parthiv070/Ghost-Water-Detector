"""
Smoke test for the XGBoost NRW classifier.
Run: python -m scripts.test_predictor  (from backend/ directory)
"""
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.ml_predictor import predict_nrw_type


SCENARIOS = [
    {
        "name": "Normal reading (expect 'none')",
        "payload": {
            "timestamp": "2026-04-19T10:15:00Z",
            "latitude": 23.082, "longitude": 72.683,
            "pressure_bar": 3.50, "flow_lpm": 320.0,
            "expected_pressure_bar": 3.50, "expected_flow_lpm": 320.0,
            "demand_factor": 1.0, "is_peak_hour": 0,
        },
    },
    {
        "name": "Pipe burst: huge pressure drop + flow surge",
        "payload": {
            "timestamp": "2026-04-19T03:30:00Z",
            "latitude": 23.085, "longitude": 72.689,
            "pressure_bar": 1.20, "flow_lpm": 640.0,
            "expected_pressure_bar": 3.50, "expected_flow_lpm": 320.0,
            "is_peak_hour": 0,
        },
    },
    {
        "name": "Slow seepage: small pressure drop, small flow increase",
        "payload": {
            "timestamp": "2026-04-19T14:45:00Z",
            "latitude": 23.078, "longitude": 72.680,
            "pressure_bar": 3.15, "flow_lpm": 355.0,
            "expected_pressure_bar": 3.50, "expected_flow_lpm": 320.0,
            "is_peak_hour": 0,
        },
    },
    {
        "name": "Illegal tap: night-time flow with normal pressure",
        "payload": {
            "timestamp": "2026-04-19T02:10:00Z",
            "latitude": 23.090, "longitude": 72.695,
            "pressure_bar": 3.45, "flow_lpm": 420.0,
            "expected_pressure_bar": 3.50, "expected_flow_lpm": 180.0,
            "is_peak_hour": 0,
        },
    },
    {
        "name": "Meter tamper: impossible low flow during peak",
        "payload": {
            "timestamp": "2026-04-19T07:30:00Z",
            "latitude": 23.083, "longitude": 72.685,
            "pressure_bar": 3.40, "flow_lpm": 40.0,
            "expected_pressure_bar": 3.50, "expected_flow_lpm": 380.0,
            "is_peak_hour": 1,
        },
    },
]


def main() -> None:
    print("Running %d scenarios..." % len(SCENARIOS))
    print("-" * 80)
    for sc in SCENARIOS:
        res = predict_nrw_type(sc["payload"])
        print(f"[{sc['name']}]")
        print(f"  nrw_type   : {res['nrw_type']}")
        print(f"  confidence : {res['confidence']:.3f}")
        top3 = sorted(res["probabilities"].items(), key=lambda kv: kv[1], reverse=True)[:3]
        print(f"  top-3      : {', '.join(f'{k}={v:.2f}' for k, v in top3)}")
        feats = res["features_used"]
        print(f"  features   : pdiff={feats['pressure_diff']:.2f} fdiff={feats['flow_diff']:.1f} "
              f"peak={feats['is_peak_hour']} hr={feats['hour']}")
        print()


if __name__ == "__main__":
    main()
