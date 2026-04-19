import uuid
from datetime import datetime, timezone, timedelta
from fastapi import HTTPException
from sqlalchemy import update, and_
from sqlalchemy.orm import Session
from ..models.anomaly import Anomaly
from ..models.work_order import WorkOrder
from ..models.user import User, UserRole
from ..utils.validators import is_valid_phone
from ..utils.logger import get_logger
from . import twilio_service

logger = get_logger(__name__)

VALID_TRANSITIONS = {
    "pending": {"sent", "failed"},
    "sent": {"acknowledged", "resolved", "failed"},
    "acknowledged": {"resolved", "failed"},
    "resolved": set(),
    "failed": {"pending", "sent"},
}

CREW_ACTIVE_STATUSES = ("pending", "sent", "acknowledged")
MAX_CREW_ACTIVE = 3
ANOMALY_MAX_AGE_HOURS = 24


def assert_transition(old: str, new: str) -> None:
    if new not in VALID_TRANSITIONS.get(old, set()):
        raise HTTPException(status_code=409, detail=f"Invalid transition: {old} → {new}")


def dispatch_anomaly(db: Session, anomaly_id: uuid.UUID, crew_id: int) -> WorkOrder:
    anomaly = db.get(Anomaly, anomaly_id)
    if anomaly is None:
        raise HTTPException(status_code=404, detail="Anomaly not found")
    if anomaly.status == "resolved":
        raise HTTPException(status_code=409, detail="Anomaly already resolved")

    age = datetime.now(timezone.utc) - anomaly.created_at.replace(tzinfo=timezone.utc) if anomaly.created_at.tzinfo is None else datetime.now(timezone.utc) - anomaly.created_at
    if age > timedelta(hours=ANOMALY_MAX_AGE_HOURS):
        raise HTTPException(status_code=400, detail="Anomaly too old to dispatch")

    crew = db.get(User, crew_id)
    if crew is None or crew.role != UserRole.crew or not crew.is_active:
        raise HTTPException(status_code=400, detail="Crew not available")
    if not crew.phone_number or not is_valid_phone(crew.phone_number):
        raise HTTPException(status_code=400, detail="Crew phone number invalid")

    existing = (
        db.query(WorkOrder)
        .filter(
            WorkOrder.anomaly_id == anomaly_id,
            WorkOrder.assigned_crew_id == crew_id,
            WorkOrder.status != "failed",
        )
        .first()
    )
    if existing:
        return existing

    active_count = (
        db.query(WorkOrder)
        .filter(
            WorkOrder.assigned_crew_id == crew_id,
            WorkOrder.status.in_(CREW_ACTIVE_STATUSES),
        )
        .count()
    )
    if active_count >= MAX_CREW_ACTIVE:
        raise HTTPException(status_code=400, detail="Crew at capacity")

    wo = WorkOrder(
        anomaly_id=anomaly_id,
        assigned_crew_id=crew_id,
        status="pending",
    )
    db.add(wo)
    db.flush()

    message = twilio_service.format_dispatch_message(
        nrw_type=anomaly.nrw_type or "unknown",
        zone=anomaly.zone,
        estimated_loss_lpd=anomaly.estimated_loss_lpd,
        latitude=float(anomaly.latitude) if anomaly.latitude else None,
        longitude=float(anomaly.longitude) if anomaly.longitude else None,
        segment_id=anomaly.segment_id,
    )

    try:
        result = twilio_service.send_whatsapp(crew.phone_number, message)
        wo.message_id = result.message_id
        wo.status = "sent"
        wo.dispatched_at = datetime.now(timezone.utc)
    except twilio_service.TwilioRateLimitError as e:
        wo.status = "failed"
        wo.last_error = f"Rate limited: {e}"
        wo.retry_count += 1
        db.flush()
        raise HTTPException(status_code=503, detail="Twilio rate limited — retry later")
    except twilio_service.TwilioError as e:
        wo.status = "failed"
        wo.last_error = str(e)
        wo.retry_count += 1
        db.flush()
        raise HTTPException(status_code=500, detail="Failed to send WhatsApp")

    db.execute(
        update(Anomaly).where(Anomaly.id == anomaly_id).values(status="dispatched")
    )
    db.flush()
    return wo


def acknowledge_work_order(db: Session, work_order_id: uuid.UUID, crew_id: int, note: str | None) -> WorkOrder:
    wo = db.get(WorkOrder, work_order_id)
    if wo is None:
        raise HTTPException(status_code=404, detail="Work order not found")
    if wo.assigned_crew_id != crew_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    if wo.status == "resolved":
        raise HTTPException(status_code=409, detail="Work order already resolved")
    if wo.status == "acknowledged":
        return wo

    assert_transition(wo.status, "acknowledged")
    now = datetime.now(timezone.utc)
    result = db.execute(
        update(WorkOrder)
        .where(and_(WorkOrder.id == work_order_id, WorkOrder.status != "resolved"))
        .values(status="acknowledged", acknowledged_at=now, crew_response=note)
    )
    if result.rowcount == 0:
        raise HTTPException(status_code=409, detail="Work order already resolved")
    db.execute(update(Anomaly).where(Anomaly.id == wo.anomaly_id).values(status="acknowledged"))
    db.flush()
    db.refresh(wo)
    return wo


RESOLUTION_KEYWORDS = [
    "done", "ok", "okay", "fixed", "resolved", "completed", "complete",
    "✅", "समाप्त", "तैयार", "સમાપ્ત", "પૂર્ણ", "finished", "ho gaya",
]

ERROR_KEYWORDS = ["error", "cannot", "can't", "unable", "not found", "❌"]


def classify_reply(body: str) -> str:
    if not body:
        return "ambiguous"
    b = body.lower().strip()
    if any(k in b for k in ERROR_KEYWORDS):
        return "error"
    if any(k in b for k in RESOLUTION_KEYWORDS):
        return "resolved"
    return "ambiguous"


def resolve_work_order(db: Session, work_order_id: uuid.UUID, crew_response: str) -> WorkOrder | None:
    wo = db.get(WorkOrder, work_order_id)
    if wo is None:
        return None
    if wo.status == "resolved":
        return wo

    now = datetime.now(timezone.utc)
    dispatched = wo.dispatched_at
    repair_min = None
    if dispatched:
        if dispatched.tzinfo is None:
            dispatched = dispatched.replace(tzinfo=timezone.utc)
        repair_min = int((now - dispatched).total_seconds() / 60)

    result = db.execute(
        update(WorkOrder)
        .where(and_(WorkOrder.id == work_order_id, WorkOrder.status != "resolved"))
        .values(
            status="resolved",
            resolved_at=now,
            crew_response=crew_response,
            repair_time_minutes=repair_min,
        )
    )
    if result.rowcount == 0:
        db.refresh(wo)
        return wo

    db.execute(update(Anomaly).where(Anomaly.id == wo.anomaly_id).values(status="resolved"))
    db.flush()
    db.refresh(wo)
    return wo
