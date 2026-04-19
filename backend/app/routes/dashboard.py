import csv
import io
import json
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func, case
from ..database import get_db
from ..models.anomaly import Anomaly
from ..models.work_order import WorkOrder
from ..models.user import User
from ..schemas.dashboard import (
    DashboardResponse, Summary, TypeStats, ZoneStats, HourBucket, SegmentStat,
)
from ..services.auth_service import get_current_user
from ..utils.validators import VALID_ZONES, parse_iso_date
from ..utils.redis_client import get_redis
from ..config import settings

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

CACHE_TTL = 300


@router.get("/summary", response_model=DashboardResponse)
def summary(
    zone: str | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if zone and zone not in VALID_ZONES:
        raise HTTPException(status_code=400, detail="Invalid zone")

    if current.role.value == "crew":
        zone = current.zone_assigned

    now = datetime.now(timezone.utc)
    if start_date:
        try:
            start = parse_iso_date(start_date)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    else:
        start = now - timedelta(days=7)

    if end_date:
        try:
            end = parse_iso_date(end_date)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    else:
        end = now

    if (end - start).days > 366:
        raise HTTPException(status_code=400, detail="Date range too large (max 1 year)")

    cache_key = f"dashboard:{zone or 'all'}:{start.date()}:{end.date()}"
    redis = get_redis()
    if redis is not None:
        try:
            cached = redis.get(cache_key)
            if cached:
                return DashboardResponse.model_validate(json.loads(cached))
        except Exception:
            pass

    q = db.query(Anomaly).filter(Anomaly.timestamp >= start, Anomaly.timestamp <= end)
    if zone:
        q = q.filter(Anomaly.zone == zone)

    total = q.count()

    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    detected_today = (
        db.query(Anomaly)
        .filter(Anomaly.detected_at >= today_start, Anomaly.detected_at <= now)
        .filter(Anomaly.zone == zone if zone else True)
        .count()
    )

    resolved_today_q = (
        db.query(Anomaly)
        .filter(Anomaly.updated_at >= today_start, Anomaly.status == "resolved")
    )
    if zone:
        resolved_today_q = resolved_today_q.filter(Anomaly.zone == zone)
    resolved_today = resolved_today_q.count()

    resolution_rate = f"{(resolved_today / detected_today * 100):.1f}%" if detected_today else "0.0%"

    avg_response_row = db.query(func.avg(WorkOrder.repair_time_minutes)).filter(
        WorkOrder.repair_time_minutes.isnot(None)
    ).scalar()
    avg_response = float(avg_response_row or 0)

    loss_prevented_row = (
        db.query(func.coalesce(func.sum(Anomaly.estimated_loss_lpd), 0))
        .filter(Anomaly.status == "resolved")
        .filter(Anomaly.timestamp >= start, Anomaly.timestamp <= end)
    )
    if zone:
        loss_prevented_row = loss_prevented_row.filter(Anomaly.zone == zone)
    loss_prevented = int(loss_prevented_row.scalar() or 0)
    cost = int(loss_prevented * settings.water_cost_per_liter)

    type_rows = (
        db.query(
            Anomaly.nrw_type,
            func.count(Anomaly.id),
            func.sum(case((Anomaly.status == "resolved", 1), else_=0)),
            func.coalesce(func.sum(Anomaly.estimated_loss_lpd), 0),
        )
        .filter(Anomaly.timestamp >= start, Anomaly.timestamp <= end)
    )
    if zone:
        type_rows = type_rows.filter(Anomaly.zone == zone)
    by_type_data: dict[str, TypeStats] = {}
    for t, c, r, l in type_rows.group_by(Anomaly.nrw_type).all():
        if not t:
            continue
        by_type_data[t] = TypeStats(
            count=int(c),
            resolved=int(r or 0),
            avg_response_min=float(avg_response),
            total_loss_lpd=int(l or 0),
        )

    zone_rows = (
        db.query(
            Anomaly.zone,
            func.count(Anomaly.id),
            func.sum(case((Anomaly.status == "resolved", 1), else_=0)),
            func.coalesce(func.sum(Anomaly.estimated_loss_lpd), 0),
        )
        .filter(Anomaly.timestamp >= start, Anomaly.timestamp <= end)
        .group_by(Anomaly.zone)
        .all()
    )
    by_zone_data = {
        z: ZoneStats(count=int(c), resolved=int(r or 0), loss_lpd=int(l or 0))
        for z, c, r, l in zone_rows
    }

    hour_rows = (
        db.query(func.extract("hour", Anomaly.timestamp).label("h"), func.count(Anomaly.id))
        .filter(Anomaly.timestamp >= start, Anomaly.timestamp <= end)
    )
    if zone:
        hour_rows = hour_rows.filter(Anomaly.zone == zone)
    hour_map = {int(h): int(c) for h, c in hour_rows.group_by("h").all()}
    hourly = [HourBucket(hour=f"{h}-{h+1}", anomalies=hour_map.get(h, 0)) for h in range(24)]

    seg_rows = (
        db.query(
            Anomaly.segment_id,
            func.count(Anomaly.id),
            func.coalesce(func.sum(Anomaly.estimated_loss_lpd), 0),
        )
        .filter(Anomaly.timestamp >= start, Anomaly.timestamp <= end, Anomaly.segment_id.isnot(None))
    )
    if zone:
        seg_rows = seg_rows.filter(Anomaly.zone == zone)
    top_segs = [
        SegmentStat(segment_id=s, anomalies=int(c), loss_lpd=int(l or 0))
        for s, c, l in seg_rows.group_by(Anomaly.segment_id).order_by(func.count(Anomaly.id).desc()).limit(5).all()
    ]

    response = DashboardResponse(
        period=f"{start.date()} to {end.date()}",
        summary=Summary(
            total_anomalies=total,
            detected_today=detected_today,
            resolved_today=resolved_today,
            resolution_rate=resolution_rate,
            avg_response_time_min=round(avg_response, 1),
            total_loss_prevented_liters=loss_prevented,
            total_loss_prevented_currency=f"₹{cost}",
        ),
        by_type=by_type_data,
        by_zone=by_zone_data,
        hourly_trend=hourly,
        top_leaky_segments=top_segs,
    )
    if redis is not None:
        try:
            redis.setex(cache_key, CACHE_TTL, response.model_dump_json())
        except Exception:
            pass
    return response


@router.get("/export/csv")
def export_csv(
    status: str | None = Query(None),
    zone: str | None = Query(None),
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current.role.value == "crew":
        zone = current.zone_assigned

    q = db.query(Anomaly)
    if status:
        q = q.filter(Anomaly.status == status)
    if zone:
        q = q.filter(Anomaly.zone == zone)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "id", "timestamp", "zone", "sensor_id", "segment_id", "nrw_type",
        "pressure_value", "z_score", "severity_score", "estimated_loss_lpd",
        "status", "latitude", "longitude", "created_at",
    ])
    for a in q.order_by(Anomaly.timestamp.desc()).all():
        writer.writerow([
            str(a.id), a.timestamp.isoformat() if a.timestamp else "",
            a.zone, a.sensor_id, a.segment_id or "", a.nrw_type or "",
            a.pressure_value, a.z_score, a.severity_score, a.estimated_loss_lpd or 0,
            a.status, a.latitude, a.longitude,
            a.created_at.isoformat() if a.created_at else "",
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=anomalies.csv"},
    )


@router.get("/crews")
def list_crews(current: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current.role.value == "crew":
        raise HTTPException(status_code=403, detail="Forbidden")
    crews = db.query(User).filter(User.role == "crew", User.is_active.is_(True)).all()
    return [
        {
            "id": c.id,
            "username": c.username,
            "zone": c.zone_assigned,
            "phone_number": c.phone_number,
        }
        for c in crews
    ]
