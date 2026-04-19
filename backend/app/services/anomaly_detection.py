from dataclasses import dataclass
from decimal import Decimal
import pandas as pd
import numpy as np
from sqlalchemy.orm import Session
from ..config import settings
from ..models.baseline_stats import BaselineStats
from ..utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class AnomalyCandidate:
    timestamp: pd.Timestamp
    zone: str
    sensor_id: str
    pressure_value: float
    baseline_pressure: float | None
    z_score: float | None
    severity_score: float
    pressure_rate_of_change: float
    latitude: float
    longitude: float
    segment_id: str | None
    expected_pressure: float | None
    nrw_type_hint: str | None


def _load_baseline(db: Session, zone: str, sensor_id: str) -> BaselineStats | None:
    return (
        db.query(BaselineStats)
        .filter(BaselineStats.zone == zone, BaselineStats.sensor_id == sensor_id)
        .first()
    )


def _update_baseline(db: Session, zone: str, sensor_id: str, values: np.ndarray) -> BaselineStats:
    baseline = _load_baseline(db, zone, sensor_id)
    alpha = settings.ewma_alpha

    if baseline is None:
        mean = float(np.mean(values))
        std = float(np.std(values)) if len(values) > 1 else 0.2
        if std < 0.05:
            std = 0.2
        baseline = BaselineStats(
            zone=zone, sensor_id=sensor_id,
            ewma_pressure=Decimal(f"{mean:.2f}"),
            ewma_std_dev=Decimal(f"{max(std, 0.05):.2f}"),
            sample_count=len(values),
        )
        db.add(baseline)
    else:
        ewma = float(baseline.ewma_pressure) if baseline.ewma_pressure else float(np.mean(values))
        ewma_std = float(baseline.ewma_std_dev) if baseline.ewma_std_dev else 0.2
        for v in values:
            diff = v - ewma
            ewma = ewma + alpha * diff
            ewma_std = (1 - alpha) * ewma_std + alpha * abs(diff)
        baseline.ewma_pressure = Decimal(f"{ewma:.2f}")
        baseline.ewma_std_dev = Decimal(f"{max(ewma_std, 0.05):.2f}")
        baseline.sample_count = (baseline.sample_count or 0) + len(values)
    db.flush()
    return baseline


def detect_anomalies(db: Session, df: pd.DataFrame) -> tuple[list[AnomalyCandidate], list[str]]:
    candidates: list[AnomalyCandidate] = []
    warnings: list[str] = []

    if df.empty:
        return candidates, warnings

    df = df.sort_values("timestamp").copy()
    df["hour"] = df["timestamp"].dt.hour

    zone_counts = df.groupby(["timestamp", "zone"])["sensor_id"].nunique()

    for (zone, sensor_id), group in df.groupby(["zone", "sensor_id"]):
        values = group["pressure_bar"].astype(float).to_numpy()
        if len(values) == 0:
            continue
        baseline = _update_baseline(db, zone, sensor_id, values)
        ewma = float(baseline.ewma_pressure)
        std = max(float(baseline.ewma_std_dev), 0.05)

        pressures = group["pressure_bar"].astype(float).to_numpy()
        timestamps = group["timestamp"].to_numpy()

        for i, row in enumerate(group.itertuples(index=False)):
            hour = int(row.hour)
            if hour in settings.morning_peak_hours:
                continue

            pv = float(row.pressure_bar)
            z = (pv - ewma) / std if std > 0 else 0.0

            if i > 0:
                dt_min = (timestamps[i] - timestamps[i - 1]) / np.timedelta64(1, "m")
                rate = (pressures[i] - pressures[i - 1]) / dt_min if dt_min > 0 else 0.0
            else:
                rate = 0.0

            is_zscore_anomaly = abs(z) >= settings.zscore_threshold and pv < ewma
            is_rate_anomaly = rate < -0.05

            if not (is_zscore_anomaly or is_rate_anomaly):
                continue

            severity = min(1.0, max(0.0, (abs(z) / 10.0) + (abs(rate) * 5.0)))

            nrw_hint = None
            if is_rate_anomaly and not is_zscore_anomaly:
                nrw_hint = "seepage"
            elif is_zscore_anomaly and rate < -0.1:
                nrw_hint = "burst"

            expected = float(row.expected_pressure_bar) if pd.notna(row.expected_pressure_bar) else None

            candidates.append(
                AnomalyCandidate(
                    timestamp=row.timestamp,
                    zone=zone,
                    sensor_id=sensor_id,
                    pressure_value=pv,
                    baseline_pressure=ewma,
                    z_score=float(z),
                    severity_score=float(severity),
                    pressure_rate_of_change=float(rate),
                    latitude=float(row.latitude),
                    longitude=float(row.longitude),
                    segment_id=row.segment_id if pd.notna(row.segment_id) else None,
                    expected_pressure=expected,
                    nrw_type_hint=nrw_hint,
                )
            )

    candidates = _suppress_zone_wide_events(candidates, df, warnings)
    return candidates, warnings


def _suppress_zone_wide_events(
    candidates: list[AnomalyCandidate], df: pd.DataFrame, warnings: list[str]
) -> list[AnomalyCandidate]:
    if not candidates:
        return candidates

    cand_df = pd.DataFrame(
        [{"timestamp": c.timestamp, "zone": c.zone, "sensor_id": c.sensor_id} for c in candidates]
    )

    bucket = cand_df.assign(t5=cand_df["timestamp"].dt.floor("5min")).groupby(["t5", "zone"])[
        "sensor_id"
    ].nunique()
    zone_sensor_counts = df.groupby("zone")["sensor_id"].nunique()

    suppressed_buckets = set()
    for (t5, zone), count in bucket.items():
        total = zone_sensor_counts.get(zone, 0)
        if total > 0 and count / total > 0.5:
            suppressed_buckets.add((t5, zone))
            warnings.append(
                f"Zone {zone} pressure drop across {count}/{total} sensors at {t5} — flagged as system_event"
            )

    if not suppressed_buckets:
        return candidates

    filtered = [
        c for c in candidates if (pd.Timestamp(c.timestamp).floor("5min"), c.zone) not in suppressed_buckets
    ]
    return filtered
