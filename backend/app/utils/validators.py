import re
from datetime import datetime

VALID_ZONES = {"Z1", "Z2", "Z3"}
VALID_NRW_TYPES = {"burst", "seepage", "illegal_tap", "unknown", "uncertain"}
VALID_STATUSES = {"detected", "classified", "localized", "dispatched", "acknowledged", "resolved", "system_event"}

PHONE_REGEX = re.compile(r"^\+?[1-9]\d{7,14}$")


def is_valid_zone(zone: str) -> bool:
    return zone in VALID_ZONES


def is_valid_phone(phone: str) -> bool:
    if not phone:
        return False
    cleaned = re.sub(r"[\s\-()]", "", phone)
    return bool(PHONE_REGEX.match(cleaned))


def normalize_phone(phone: str) -> str:
    return re.sub(r"[\s\-()]", "", phone)


def mask_phone(phone: str) -> str:
    if not phone or len(phone) < 4:
        return "****"
    return phone[:3] + "-**-****" + phone[-2:]


def parse_iso_date(value: str) -> datetime:
    try:
        if value.endswith("Z"):
            value = value.replace("Z", "+00:00")
        return datetime.fromisoformat(value)
    except Exception as e:
        raise ValueError(f"Invalid ISO date: {value}") from e


def is_valid_pressure(value: float) -> bool:
    return 0.5 <= value <= 5.0
