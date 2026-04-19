import math
from dataclasses import dataclass
from sqlalchemy.orm import Session
from sqlalchemy import distinct
from ..models.pressure_reading import PressureReading
from ..utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class LocalizationResult:
    segment_id: str | None
    nearby_segments: list[dict]
    confidence: str
    warnings: list[str]


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def localize_anomaly(db: Session, lat: float, lon: float, zone: str) -> LocalizationResult:
    warnings: list[str] = []

    segments = (
        db.query(
            PressureReading.segment_id,
            PressureReading.latitude,
            PressureReading.longitude,
        )
        .filter(PressureReading.zone == zone, PressureReading.segment_id.isnot(None))
        .distinct(PressureReading.segment_id)
        .limit(500)
        .all()
    )

    if not segments:
        warnings.append(f"No GIS segments for zone {zone}; using zone-level fallback")
        return LocalizationResult(segment_id=None, nearby_segments=[], confidence="low", warnings=warnings)

    scored = []
    for seg_id, seg_lat, seg_lon in segments:
        if seg_lat is None or seg_lon is None:
            continue
        d = _haversine_m(lat, lon, float(seg_lat), float(seg_lon))
        scored.append((d, seg_id, float(seg_lat), float(seg_lon)))

    if not scored:
        return LocalizationResult(segment_id=None, nearby_segments=[], confidence="low", warnings=warnings)

    scored.sort(key=lambda x: x[0])
    best = scored[0]
    nearby = [
        {"segment_id": s[1], "distance_m": round(s[0], 1), "lat": s[2], "lng": s[3]}
        for s in scored[:3]
    ]

    confidence = "high"
    if best[0] > 50:
        confidence = "medium"
    if best[0] > 200:
        confidence = "low"
        warnings.append(f"Nearest segment is {best[0]:.0f}m away — low confidence")

    return LocalizationResult(
        segment_id=best[1], nearby_segments=nearby, confidence=confidence, warnings=warnings
    )
