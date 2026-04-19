import uuid
import math
from decimal import Decimal
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import desc
from ..database import get_db
from ..models.anomaly import Anomaly
from ..models.work_order import WorkOrder
from ..models.user import User
from ..schemas.anomaly import AnomalyOut, AnomalyList, UploadResponse, PredictRequest, PredictResponse
from ..services.auth_service import get_current_user
from ..services.ml_predictor import predict_nrw_type
from ..services import dispatch_service
from ..models.user import UserRole
from ..models.work_order import WorkOrder
from sqlalchemy import func
from ..utils.validators import VALID_ZONES, VALID_NRW_TYPES, VALID_STATUSES, parse_iso_date
from ..utils.redis_client import get_redis
from ..utils.audit import log_action
from ..utils.logger import get_logger
from ..config import settings

router = APIRouter(prefix="/api/anomalies", tags=["anomalies"])
logger = get_logger(__name__)

MAX_UPLOAD_BYTES = settings.max_upload_mb * 1024 * 1024


def _run_ingestion(job_id: str, data: bytes, user_id: int) -> None:
    """Inline ingestion fallback when Celery worker is not available."""
    try:
        from ..workers.tasks import process_upload
        process_upload.apply(args=[job_id, data, user_id])
    except Exception as e:
        logger.exception("Inline ingestion failed for job %s: %s", job_id, e)
        r = get_redis()
        if r is not None:
            try:
                r.hset(f"job:{job_id}", mapping={"status": "failed", "error": str(e)[:500]})
            except Exception:
                pass


@router.post("/upload", response_model=UploadResponse, status_code=202)
async def upload_csv(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current.role.value not in ("admin", "engineer"):
        raise HTTPException(status_code=403, detail="Forbidden")

    data = await file.read()
    if len(data) == 0:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large")

    job_id = str(uuid.uuid4())
    redis = get_redis()
    if redis is not None:
        try:
            redis.hset(f"job:{job_id}", mapping={"status": "queued", "uploader": str(current.id)})
        except Exception:
            pass

    log_action(db, current.id, "upload_csv", {"job_id": job_id, "filename": file.filename, "size": len(data)})
    db.commit()

    queued_via_celery = False
    try:
        from ..workers.tasks import process_upload
        process_upload.delay(job_id, data, current.id)
        queued_via_celery = True
    except Exception as e:
        logger.info("Celery unavailable (%s); running ingestion in background task", e)

    if not queued_via_celery:
        background.add_task(_run_ingestion, job_id, data, current.id)

    lines = data.count(b"\n")
    return UploadResponse(
        job_id=job_id,
        status="processing",
        message=f"File queued for processing. Estimate: {max(5, lines // 200)} seconds",
        data_points=max(0, lines - 1),
    )


@router.get("/jobs/{job_id}")
def get_job_status(job_id: str, current: User = Depends(get_current_user)):
    redis = get_redis()
    if redis is None:
        raise HTTPException(status_code=503, detail="Job tracking unavailable (Redis down)")
    data = redis.hgetall(f"job:{job_id}")
    if not data:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"job_id": job_id, **data}


@router.get("", response_model=AnomalyList)
def list_anomalies(
    zone: str | None = Query(None),
    status: str | None = Query(None),
    nrw_type: str | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if zone and zone not in VALID_ZONES:
        raise HTTPException(status_code=400, detail="Invalid zone")
    if status and status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status")
    if nrw_type and nrw_type not in VALID_NRW_TYPES:
        raise HTTPException(status_code=400, detail="Invalid nrw_type")

    if current.role.value == "crew":
        if zone and zone != current.zone_assigned:
            raise HTTPException(status_code=403, detail="Forbidden")
        zone = current.zone_assigned

    total_count = db.query(Anomaly).count()

    q = db.query(Anomaly)
    if zone:
        q = q.filter(Anomaly.zone == zone)
    if status:
        q = q.filter(Anomaly.status == status)
    if nrw_type:
        q = q.filter(Anomaly.nrw_type == nrw_type)
    if start_date:
        try:
            sd = parse_iso_date(start_date)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        q = q.filter(Anomaly.timestamp >= sd)
    if end_date:
        try:
            ed = parse_iso_date(end_date)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        q = q.filter(Anomaly.timestamp <= ed)

    filtered_count = q.count()
    items = q.order_by(desc(Anomaly.timestamp)).offset(offset).limit(limit).all()

    total_pages = max(1, math.ceil(filtered_count / limit))
    page = (offset // limit) + 1

    return AnomalyList(
        total_count=total_count,
        filtered_count=filtered_count,
        anomalies=[AnomalyOut.model_validate(a) for a in items],
        page=page,
        total_pages=total_pages,
    )


NRW_MAP = {
    "pipe_burst": "burst",
    "slow_seepage": "seepage",
    "illegal_tap": "illegal_tap",
    "meter_tamper": "illegal_tap",
    "none": None,
}


def _pick_best_crew(db: Session, zone: str | None) -> User | None:
    """Return the least-loaded active crew — prefers zone match, falls back to any crew."""
    active_counts = (
        db.query(WorkOrder.assigned_crew_id, func.count(WorkOrder.id).label("n"))
        .filter(WorkOrder.status.in_(dispatch_service.CREW_ACTIVE_STATUSES))
        .group_by(WorkOrder.assigned_crew_id)
        .all()
    )
    load = {cid: n for cid, n in active_counts}

    q = db.query(User).filter(
        User.role == UserRole.crew,
        User.is_active == True,
        User.phone_number.isnot(None),
    )
    zone_crews = q.filter(User.zone_assigned == zone).all() if zone else []
    crews = zone_crews or q.all()
    if not crews:
        return None
    crews.sort(key=lambda c: load.get(c.id, 0))
    if load.get(crews[0].id, 0) >= dispatch_service.MAX_CREW_ACTIVE:
        return None
    return crews[0]


@router.get("/sensor-defaults")
def sensor_defaults(
    zone: str | None = Query(None),
    sensor_id: str | None = Query(None),
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns per-sensor defaults (lat/lng/expected pressure & flow/segment)
    derived from the dataset. Used by the manual predict form to autofill."""
    from sqlalchemy import func as _f
    from ..models.pressure_reading import PressureReading

    q = (
        db.query(
            PressureReading.zone,
            PressureReading.sensor_id,
            _f.avg(PressureReading.latitude).label("latitude"),
            _f.avg(PressureReading.longitude).label("longitude"),
            _f.avg(PressureReading.expected_pressure_bar).label("expected_pressure_bar"),
            _f.avg(PressureReading.flow_lpm).label("expected_flow_lpm"),
            _f.max(PressureReading.segment_id).label("segment_id"),
            _f.count(PressureReading.id).label("sample_count"),
        )
        .group_by(PressureReading.zone, PressureReading.sensor_id)
        .order_by(PressureReading.zone, PressureReading.sensor_id)
    )
    if zone:
        q = q.filter(PressureReading.zone == zone)
    if sensor_id:
        q = q.filter(PressureReading.sensor_id == sensor_id)

    rows = q.all()
    return {
        "count": len(rows),
        "sensors": [
            {
                "zone": r.zone,
                "sensor_id": r.sensor_id,
                "segment_id": r.segment_id,
                "latitude": round(float(r.latitude), 6) if r.latitude is not None else None,
                "longitude": round(float(r.longitude), 6) if r.longitude is not None else None,
                "expected_pressure_bar": round(float(r.expected_pressure_bar), 2) if r.expected_pressure_bar is not None else None,
                "expected_flow_lpm": round(float(r.expected_flow_lpm), 2) if r.expected_flow_lpm is not None else None,
                "sample_count": int(r.sample_count),
            }
            for r in rows
        ],
    }


@router.post("/predict", response_model=PredictResponse)
def predict(
    payload: PredictRequest,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current.role.value not in ("admin", "engineer"):
        raise HTTPException(status_code=403, detail="Forbidden")
    if payload.zone not in VALID_ZONES:
        raise HTTPException(status_code=400, detail=f"Invalid zone. Allowed: {sorted(VALID_ZONES)}")

    try:
        result = predict_nrw_type(payload.model_dump())
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=f"Model not loaded: {e}")
    except Exception as e:
        logger.exception("Predict failed: %s", e)
        raise HTTPException(status_code=500, detail="Prediction failed")

    raw_type = result["nrw_type"]
    confidence = result["confidence"]
    mapped = NRW_MAP.get(raw_type, raw_type)

    anomaly_id: uuid.UUID | None = None
    persisted = False
    dispatched = False
    work_order_id: uuid.UUID | None = None
    crew_id: int | None = None
    crew_name: str | None = None
    crew_phone: str | None = None
    dispatch_error: str | None = None

    if payload.persist and payload.anomaly == 1 and mapped is not None:
        ts = payload.timestamp or datetime.now(timezone.utc)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)

        expected_p = payload.expected_pressure_bar if payload.expected_pressure_bar is not None else payload.pressure_bar
        pressure_diff = result["features_used"]["pressure_diff"]
        base_loss = settings.base_loss_lpd
        loss_est = max(base_loss, int(abs(pressure_diff) * 1000 + abs(result["features_used"]["flow_diff"]) * 5))

        anomaly = Anomaly(
            timestamp=ts,
            zone=payload.zone,
            sensor_id=payload.sensor_id,
            pressure_value=Decimal(f"{payload.pressure_bar:.2f}"),
            baseline_pressure=Decimal(f"{expected_p:.2f}"),
            z_score=Decimal(f"{pressure_diff:.2f}"),
            severity_score=Decimal(f"{min(0.99, confidence):.2f}"),
            detected=True,
            nrw_type=mapped,
            confidence_score=Decimal(f"{confidence:.2f}"),
            latitude=Decimal(f"{payload.latitude:.6f}"),
            longitude=Decimal(f"{payload.longitude:.6f}"),
            segment_id=payload.segment_id,
            estimated_loss_lpd=loss_est,
            status="classified",
        )
        db.add(anomaly)
        db.commit()
        db.refresh(anomaly)
        anomaly_id = anomaly.id
        persisted = True
        log_action(db, current.id, "manual_predict", {
            "anomaly_id": str(anomaly_id), "nrw_type": mapped, "confidence": confidence,
        })
        db.commit()

        crew = _pick_best_crew(db, payload.zone)
        if crew is None:
            dispatch_error = "No available crew with phone number"
        else:
            try:
                wo = dispatch_service.dispatch_anomaly(db, anomaly_id, crew.id)
                db.commit()
                dispatched = wo.status == "sent"
                work_order_id = wo.id
                crew_id = crew.id
                crew_name = crew.username
                crew_phone = crew.phone_number
                if not dispatched:
                    dispatch_error = wo.last_error or f"status={wo.status}"
                log_action(db, current.id, "auto_dispatch", {
                    "anomaly_id": str(anomaly_id), "work_order_id": str(wo.id),
                    "crew_id": crew.id, "status": wo.status,
                })
                db.commit()
            except HTTPException as e:
                dispatch_error = e.detail
                db.rollback()
            except Exception as e:
                logger.exception("Auto-dispatch failed: %s", e)
                dispatch_error = str(e)[:300]
                db.rollback()

    return PredictResponse(
        nrw_type=raw_type,
        mapped_nrw_type=mapped,
        confidence=confidence,
        probabilities=result["probabilities"],
        features_used=result["features_used"],
        latitude=payload.latitude,
        longitude=payload.longitude,
        zone=payload.zone,
        sensor_id=payload.sensor_id,
        segment_id=payload.segment_id,
        anomaly_id=anomaly_id,
        persisted=persisted,
        dispatched=dispatched,
        work_order_id=work_order_id,
        crew_id=crew_id,
        crew_name=crew_name,
        crew_phone=crew_phone,
        dispatch_error=dispatch_error,
    )


@router.get("/{anomaly_id}")
def get_anomaly(
    anomaly_id: str,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        aid = uuid.UUID(anomaly_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid anomaly ID")

    a = db.get(Anomaly, aid)
    if a is None:
        raise HTTPException(status_code=404, detail="Anomaly not found")

    if current.role.value == "crew" and a.zone != current.zone_assigned:
        raise HTTPException(status_code=403, detail="Forbidden")

    related = (
        db.query(Anomaly)
        .filter(Anomaly.sensor_id == a.sensor_id, Anomaly.id != a.id)
        .order_by(desc(Anomaly.timestamp))
        .limit(5)
        .all()
    )

    work_orders = db.query(WorkOrder).filter(WorkOrder.anomaly_id == a.id).all()

    base = AnomalyOut.model_validate(a).model_dump(mode="json")
    base["related_anomalies"] = [
        {
            "id": str(r.id),
            "timestamp": r.timestamp.isoformat() if r.timestamp else None,
            "z_score": float(r.z_score) if r.z_score is not None else None,
        }
        for r in related
    ]
    base["work_orders"] = [
        {
            "id": str(wo.id),
            "assigned_crew_id": wo.assigned_crew_id,
            "crew_name": wo.crew.username if wo.crew else None,
            "status": wo.status,
            "dispatched_at": wo.dispatched_at.isoformat() if wo.dispatched_at else None,
            "message_id": wo.message_id,
        }
        for wo in work_orders
    ]
    return base
