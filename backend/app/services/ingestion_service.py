import io
import pandas as pd
from dataclasses import dataclass
from ..utils.logger import get_logger
from ..utils.validators import is_valid_pressure

logger = get_logger(__name__)

REQUIRED_COLUMNS = {
    "timestamp",
    "zone",
    "sensor_id",
    "pressure_bar",
    "latitude",
    "longitude",
}
OPTIONAL_COLUMNS = {
    "flow_lpm",
    "expected_pressure_bar",
    "segment_id",
    "demand_peak_flag",
    "anomaly_flag",
    "nrw_type",
    "estimated_loss_liters",
}


class CSVValidationError(Exception):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


@dataclass
class IngestionResult:
    df: pd.DataFrame
    skipped_rows: int
    warnings: list[str]


def parse_and_validate_csv(raw_bytes: bytes) -> IngestionResult:
    errors: list[str] = []
    warnings: list[str] = []

    try:
        df = pd.read_csv(io.BytesIO(raw_bytes))
    except Exception as e:
        raise CSVValidationError([f"Failed to parse CSV: {e}"])

    if df.empty:
        raise CSVValidationError(["CSV has no data rows"])

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise CSVValidationError([f"Missing required column: {c}" for c in sorted(missing)])

    try:
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    except Exception as e:
        raise CSVValidationError([f"Timestamp parse error: {e}"])

    bad_ts_count = df["timestamp"].isna().sum()
    if bad_ts_count:
        warnings.append(f"Dropped {bad_ts_count} rows with unparseable timestamps")
        df = df.dropna(subset=["timestamp"])

    before = len(df)
    df = df.drop_duplicates(subset=["timestamp", "sensor_id"], keep="first").sort_values("timestamp")
    deduped = before - len(df)
    if deduped:
        warnings.append(f"Removed {deduped} duplicate (timestamp, sensor_id) rows")

    df["pressure_bar"] = pd.to_numeric(df["pressure_bar"], errors="coerce")
    invalid_mask = ~df["pressure_bar"].apply(lambda v: pd.notna(v) and is_valid_pressure(float(v)))
    skipped_invalid = int(invalid_mask.sum())
    if skipped_invalid:
        invalid_pct = skipped_invalid / len(df) * 100
        warnings.append(f"Skipped {skipped_invalid} readings with out-of-range pressure ({invalid_pct:.1f}%)")
        if invalid_pct > 5.0:
            warnings.append("WARNING: >5% of readings invalid — check sensor maintenance")
        df = df[~invalid_mask]

    df = df.groupby("sensor_id", group_keys=False).apply(
        lambda g: g.assign(
            pressure_bar=g["pressure_bar"].ffill(limit=3),
            interpolated=g["pressure_bar"].isna().shift(fill_value=False),
        )
    )
    df = df.dropna(subset=["pressure_bar"])

    if "flow_lpm" not in df.columns:
        df["flow_lpm"] = 0.0
    else:
        df["flow_lpm"] = pd.to_numeric(df["flow_lpm"], errors="coerce").fillna(0)

    if "expected_pressure_bar" not in df.columns:
        df["expected_pressure_bar"] = None
    else:
        df["expected_pressure_bar"] = pd.to_numeric(df["expected_pressure_bar"], errors="coerce")

    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    df = df.dropna(subset=["latitude", "longitude"])

    if "segment_id" not in df.columns:
        df["segment_id"] = None
    if "demand_peak_flag" not in df.columns:
        df["demand_peak_flag"] = False
    else:
        df["demand_peak_flag"] = df["demand_peak_flag"].astype(bool)

    interval_sec = None
    if len(df) >= 2:
        sorted_ts = df["timestamp"].sort_values().iloc[:2]
        interval_sec = (sorted_ts.iloc[1] - sorted_ts.iloc[0]).total_seconds()
        if interval_sec and interval_sec < 300:
            df = _downsample_to_5min(df)
            warnings.append("Downsampled sub-5-min readings to 5-min buckets")

    if df.empty:
        raise CSVValidationError(["No valid rows after cleaning"])

    return IngestionResult(df=df, skipped_rows=skipped_invalid, warnings=warnings)


def _downsample_to_5min(df: pd.DataFrame) -> pd.DataFrame:
    df = df.set_index("timestamp")
    grouped = (
        df.groupby(["sensor_id", "zone"])
        .resample("5min")
        .agg(
            {
                "pressure_bar": "mean",
                "flow_lpm": "mean",
                "expected_pressure_bar": "mean",
                "latitude": "first",
                "longitude": "first",
                "segment_id": "first",
                "demand_peak_flag": "max",
            }
        )
        .dropna(subset=["pressure_bar"])
        .reset_index()
    )
    return grouped
