from ..config import settings


def estimate_loss_lpd(
    current_pressure: float,
    expected_pressure: float | None,
    zone: str | None = None,
    hour: int | None = None,
) -> int:
    if expected_pressure is None or expected_pressure <= 0:
        expected_pressure = settings.default_expected_pressure_bar

    capped = max(current_pressure, 1.0)
    ratio = capped / expected_pressure
    base = settings.base_loss_lpd
    loss = base * (1.0 + (1.0 - ratio) * 5.0)

    if current_pressure < 1.0:
        loss *= 2.5

    return max(100, int(round(loss)))
