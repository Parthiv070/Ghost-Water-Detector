from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from ..database import get_db
from ..models.work_order import WorkOrder
from ..models.user import User, UserRole
from ..services.dispatch_service import classify_reply, resolve_work_order
from ..services.twilio_service import validate_twilio_signature
from ..services.websocket_manager import broadcast
from ..utils.redis_client import get_redis
from ..utils.logger import get_logger

router = APIRouter(prefix="/webhooks", tags=["webhooks"])
logger = get_logger(__name__)


@router.post("/whatsapp-reply")
async def whatsapp_reply(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    params = {k: str(v) for k, v in form.items()}

    signature = request.headers.get("X-Twilio-Signature")
    url = str(request.url)
    if not validate_twilio_signature(url, params, signature):
        logger.warning("Invalid Twilio signature for %s", url)
        raise HTTPException(status_code=403, detail="invalid_signature")

    message_sid = params.get("MessageSid")
    body = params.get("Body", "")
    from_phone = params.get("From", "")

    if not message_sid or not from_phone:
        return {"status": "received"}

    redis = get_redis()
    idem_key = f"twilio_msg:{message_sid}"
    if redis is not None:
        try:
            if not redis.set(idem_key, "1", nx=True, ex=3600):
                return {"status": "received"}
        except Exception:
            pass

    sender_phone = from_phone.replace("whatsapp:", "").strip()
    crew = (
        db.query(User)
        .filter(User.role == UserRole.crew, User.phone_number == sender_phone)
        .first()
    )
    wo = None
    if crew is not None:
        wo = (
            db.query(WorkOrder)
            .filter(
                WorkOrder.assigned_crew_id == crew.id,
                WorkOrder.status.in_(("sent", "acknowledged", "pending")),
            )
            .order_by(WorkOrder.dispatched_at.desc().nullslast(), WorkOrder.created_at.desc())
            .first()
        )
    if wo is None:
        logger.info("No active work order for from=%s body=%r", sender_phone, body[:60])
        return {"status": "received"}

    intent = classify_reply(body)
    if intent == "resolved":
        updated = resolve_work_order(db, wo.id, body)
        db.commit()
        if updated:
            await broadcast(
                "work_order_resolved",
                {
                    "work_order_id": str(updated.id),
                    "anomaly_id": str(updated.anomaly_id),
                    "repair_time_minutes": updated.repair_time_minutes,
                    "resolved_at": updated.resolved_at.isoformat() if updated.resolved_at else None,
                },
            )
            if redis is not None:
                try:
                    redis.delete("dashboard_summary")
                except Exception:
                    pass
    elif intent == "error":
        wo.crew_response = body
        wo.status = "failed"
        wo.last_error = f"Crew error: {body[:200]}"
        db.commit()
        await broadcast("work_order_error", {"work_order_id": str(wo.id), "message": body})
    else:
        wo.crew_response = body
        db.commit()

    return {"status": "received"}
