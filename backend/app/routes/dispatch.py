import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload
from ..database import get_db
from ..models.anomaly import Anomaly
from ..models.work_order import WorkOrder
from ..models.user import User
from ..schemas.anomaly import DispatchRequest, DispatchResponse
from ..schemas.work_order import WorkOrderOut, WorkOrderList, AcknowledgeRequest, AcknowledgeResponse
from ..services.auth_service import get_current_user
from ..services.dispatch_service import dispatch_anomaly, acknowledge_work_order
from ..services.twilio_service import format_dispatch_message
from ..services.websocket_manager import broadcast
from ..utils.validators import VALID_ZONES, mask_phone
from ..utils.audit import log_action

router = APIRouter(prefix="/api", tags=["dispatch"])


def _serialize(wo: WorkOrder, include_preview: bool = False) -> dict:
    a = wo.anomaly
    crew = wo.crew
    payload = {
        "id": wo.id,
        "anomaly_id": wo.anomaly_id,
        "anomaly_type": a.nrw_type if a else None,
        "zone": a.zone if a else None,
        "segment_id": a.segment_id if a else None,
        "latitude": a.latitude if a else None,
        "longitude": a.longitude if a else None,
        "assigned_crew_id": wo.assigned_crew_id,
        "crew_name": crew.username if crew else None,
        "crew_phone": mask_phone(crew.phone_number) if crew and crew.phone_number else None,
        "dispatched_at": wo.dispatched_at,
        "status": wo.status,
        "message_id": wo.message_id,
        "acknowledged_at": wo.acknowledged_at,
        "resolved_at": wo.resolved_at,
        "crew_response": wo.crew_response,
        "repair_time_minutes": wo.repair_time_minutes,
        "estimated_loss_lpd": a.estimated_loss_lpd if a else None,
        "created_at": wo.created_at,
    }
    if include_preview and a:
        payload["whatsapp_preview"] = format_dispatch_message(
            nrw_type=a.nrw_type or "unknown",
            zone=a.zone,
            estimated_loss_lpd=a.estimated_loss_lpd,
            latitude=float(a.latitude) if a.latitude else None,
            longitude=float(a.longitude) if a.longitude else None,
            segment_id=a.segment_id,
        )
    return payload


@router.post("/anomalies/{anomaly_id}/dispatch", response_model=WorkOrderOut, status_code=202)
async def dispatch(
    anomaly_id: str,
    payload: DispatchRequest,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current.role.value not in ("admin", "engineer"):
        raise HTTPException(status_code=403, detail="Forbidden")

    try:
        aid = uuid.UUID(anomaly_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid anomaly ID")

    wo = dispatch_anomaly(db, aid, payload.crew_id)
    log_action(db, current.id, "dispatch", {"anomaly_id": str(aid), "crew_id": payload.crew_id})
    db.commit()

    data = _serialize(wo, include_preview=True)
    await broadcast("work_order_dispatched", {k: (str(v) if hasattr(v, "hex") else v) for k, v in data.items()})
    return data


@router.get("/work-orders", response_model=WorkOrderList)
def list_work_orders(
    status: str | None = Query(None),
    crew_id: int | None = Query(None),
    zone: str | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if zone and zone not in VALID_ZONES:
        raise HTTPException(status_code=400, detail="Invalid zone")

    q = db.query(WorkOrder).options(joinedload(WorkOrder.anomaly), joinedload(WorkOrder.crew))

    if current.role.value == "crew":
        q = q.filter(WorkOrder.assigned_crew_id == current.id)
    else:
        if crew_id is not None:
            q = q.filter(WorkOrder.assigned_crew_id == crew_id)

    if status:
        q = q.filter(WorkOrder.status == status)
    if zone:
        q = q.join(Anomaly).filter(Anomaly.zone == zone)

    total = q.count()
    rows = q.order_by(WorkOrder.created_at.desc()).offset(offset).limit(limit).all()
    return WorkOrderList(total_count=total, work_orders=[_serialize(r) for r in rows])


@router.post("/work-orders/{work_order_id}/acknowledge", response_model=AcknowledgeResponse)
async def acknowledge(
    work_order_id: str,
    payload: AcknowledgeRequest,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        wid = uuid.UUID(work_order_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid work order ID")

    wo = acknowledge_work_order(db, wid, current.id, payload.status_update)
    log_action(db, current.id, "acknowledge", {"work_order_id": str(wid)})
    db.commit()

    await broadcast(
        "work_order_acknowledged",
        {"work_order_id": str(wo.id), "acknowledged_at": wo.acknowledged_at.isoformat() if wo.acknowledged_at else None},
    )
    return AcknowledgeResponse(
        work_order_id=wo.id,
        status=wo.status,
        acknowledged_at=wo.acknowledged_at or datetime.now(timezone.utc),
    )
