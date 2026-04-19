from dataclasses import dataclass
from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException
from twilio.request_validator import RequestValidator
from ..config import settings
from ..utils.logger import get_logger

logger = get_logger(__name__)


class TwilioError(Exception):
    pass


class TwilioRateLimitError(TwilioError):
    pass


@dataclass
class SendResult:
    message_id: str
    status: str


_client: Client | None = None


def _get_client() -> Client:
    global _client
    if _client is None:
        _client = Client(settings.twilio_account_sid, settings.twilio_auth_token)
    return _client


def is_configured() -> bool:
    return (
        settings.twilio_account_sid
        and not settings.twilio_account_sid.startswith("PLACEHOLDER")
        and settings.twilio_auth_token
        and not settings.twilio_auth_token.startswith("PLACEHOLDER")
    )


def send_whatsapp(to_phone: str, body: str) -> SendResult:
    if not is_configured():
        logger.warning("Twilio not configured; using fake send for %s", to_phone)
        fake_id = f"SIM_{abs(hash(to_phone + body)) % 10**12}"
        return SendResult(message_id=fake_id, status="sent")

    to = to_phone if to_phone.startswith("whatsapp:") else f"whatsapp:{to_phone}"
    try:
        client = _get_client()
        msg = client.messages.create(
            from_=settings.twilio_whatsapp_from,
            body=body,
            to=to,
        )
        return SendResult(message_id=msg.sid, status=msg.status or "queued")
    except TwilioRestException as e:
        logger.error("Twilio error for %s: %s (code=%s)", to_phone, e, e.code)
        if e.code == 20429 or e.status == 429:
            raise TwilioRateLimitError(str(e)) from e
        raise TwilioError(str(e)) from e


def validate_twilio_signature(url: str, params: dict[str, str], signature: str | None) -> bool:
    if not is_configured() or not signature:
        return True
    validator = RequestValidator(settings.twilio_auth_token)
    return validator.validate(url, params, signature)


def format_dispatch_message(
    nrw_type: str,
    zone: str,
    estimated_loss_lpd: int | None,
    latitude: float | None,
    longitude: float | None,
    segment_id: str | None,
) -> str:
    type_label = {
        "burst": "🚨 BURST DETECTED",
        "seepage": "💧 SEEPAGE DETECTED",
        "illegal_tap": "⚠️ ILLEGAL TAP",
        "uncertain": "❓ POSSIBLE LEAK",
        "unknown": "❓ UNKNOWN LEAK TYPE",
    }.get(nrw_type, "⚠️ ANOMALY")

    loss_str = f"{estimated_loss_lpd:,} L/day" if estimated_loss_lpd else "unknown"
    loc = ""
    if latitude is not None and longitude is not None:
        loc = f" | GPS: {latitude:.6f}, {longitude:.6f}"
    seg = f" | Segment: {segment_id}" if segment_id else ""
    return (
        f"{type_label} | Zone {zone}{seg} | Est. Loss: {loss_str}{loc}"
        " | Reply DONE when fixed"
    )
