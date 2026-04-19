import io
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
import pandas as pd
from celery.utils.log import get_task_logger
from sqlalchemy import update
from ..database import db_session
from ..models.anomaly import Anomaly
from ..models.pressure_reading import PressureReading
from ..models.work_order import WorkOrder
from ..models.user import User, UserRole
from ..services.ingestion_service import parse_and_validate_csv, CSVValidationError
from ..services.anomaly_detection import detect_anomalies
from ..services.classification import classify_anomaly
from ..services.localization import localize_anomaly
from ..services.volume_calculator import estimate_loss_lpd
from ..services.twilio_service import send_whatsapp, format_dispatch_message, TwilioError, TwilioRateLimitError
from ..utils.redis_client import get_redis
from .celery_app import celery

logger = get_task_logger(__name__)


@celery.task(bind=True, name="app.workers.tasks.process_upload", max_retries=2)
def process_upload(self, job_id: str, raw_bytes: bytes, uploader_id: int | None = None) -> dict:
    redis = get_redis()
    redis.hset(f"job:{job_id}", mapping={"status": "processing", "started_at": datetime.now(timezone.utc).isoformat()})

    try:
        result = parse_and_validate_csv(raw_bytes)
    except CSVValidationError as e:
        redis.hset(f"job:{job_id}", mapping={"status": "failed", "errors": ";".join(e.errors)})
        return {"status": "failed", "errors": e.errors}

    with db_session() as db:
        rows = []
        for r in result.df.itertuples(index=False):
            rows.append(
                PressureReading(
                    timestamp=pd.Timestamp(r.timestamp).to_pydatetime(),
                    zone=str(r.zone),
                    sensor_id=str(r.sensor_id),
                    pressure_bar=Decimal(f"{float(r.pressure_bar):.2f}"),
                    flow_lpm=Decimal(f"{float(r.flow_lpm or 0):.2f}"),
                    expected_pressure_bar=(
                        Decimal(f"{float(r.expected_pressure_bar):.2f}")
                        if pd.notna(r.expected_pressure_bar)
                        else None
                    ),
                    latitude=Decimal(f"{float(r.latitude):.6f}"),
                    longitude=Decimal(f"{float(r.longitude):.6f}"),
                    segment_id=str(r.segment_id) if pd.notna(r.segment_id) else None,
                    demand_peak_flag=bool(r.demand_peak_flag),
                    interpolated=bool(getattr(r, "interpolated", False)),
                )
            )
        if rows:
            db.bulk_save_objects(rows)
        db.flush()

        candidates, warnings = detect_anomalies(db, result.df)

        created_ids: list[str] = []
        for c in candidates:
            features = {
                "pressure_value": c.pressure_value,
                "baseline_pressure": c.baseline_pressure,
                "z_score": c.z_score,
                "pressure_rate_of_change": c.pressure_rate_of_change,
                "severity_score": c.severity_score,
                "hour": pd.Timestamp(c.timestamp).hour,
                "expected_pressure": c.expected_pressure,
                "cross_sensor_correlation": None,
                "hint": c.nrw_type_hint,
            }
            classification = classify_anomaly(features)
            loc = localize_anomaly(db, c.latitude, c.longitude, c.zone)
            loss = estimate_loss_lpd(c.pressure_value, c.expected_pressure, c.zone)

            anomaly = Anomaly(
                timestamp=pd.Timestamp(c.timestamp).to_pydatetime(),
                zone=c.zone,
                sensor_id=c.sensor_id,
                pressure_value=Decimal(f"{c.pressure_value:.2f}"),
                baseline_pressure=Decimal(f"{c.baseline_pressure:.2f}") if c.baseline_pressure else None,
                z_score=Decimal(f"{c.z_score:.2f}") if c.z_score is not None else None,
                severity_score=Decimal(f"{c.severity_score:.2f}"),
                pressure_rate_of_change=Decimal(f"{c.pressure_rate_of_change:.4f}"),
                detected=True,
                nrw_type=classification.nrw_type,
                confidence_score=Decimal(f"{classification.confidence:.2f}"),
                latitude=Decimal(f"{c.latitude:.6f}"),
                longitude=Decimal(f"{c.longitude:.6f}"),
                segment_id=loc.segment_id or c.segment_id,
                nearby_segments=loc.nearby_segments or None,
                estimated_loss_lpd=loss,
                status=classification.status,
                warnings=(loc.warnings or None),
            )
            db.add(anomaly)
            db.flush()
            created_ids.append(str(anomaly.id))

    redis.hset(
        f"job:{job_id}",
        mapping={
            "status": "completed",
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "anomalies_detected": str(len(created_ids)),
            "warnings": ";".join(warnings + result.warnings),
        },
    )
    return {"status": "completed", "anomaly_ids": created_ids}


@celery.task(bind=True, name="app.workers.tasks.send_whatsapp_with_retry", max_retries=3)
def send_whatsapp_with_retry(self, to_phone: str, body: str, work_order_id: str) -> dict:
    try:
        result = send_whatsapp(to_phone, body)
        with db_session() as db:
            db.execute(
                update(WorkOrder)
                .where(WorkOrder.id == uuid.UUID(work_order_id))
                .values(message_id=result.message_id, status="sent", dispatched_at=datetime.now(timezone.utc))
            )
        return {"status": "sent", "message_id": result.message_id}
    except TwilioRateLimitError as e:
        countdown = 2 ** (self.request.retries + 1)
        raise self.retry(exc=e, countdown=countdown)
    except TwilioError as e:
        with db_session() as db:
            db.execute(
                update(WorkOrder)
                .where(WorkOrder.id == uuid.UUID(work_order_id))
                .values(status="failed", last_error=str(e), retry_count=WorkOrder.retry_count + 1)
            )
        if self.request.retries < 2:
            raise self.retry(exc=e, countdown=30)
        return {"status": "failed", "error": str(e)}


@celery.task(name="app.workers.tasks.check_stale_work_orders")
def check_stale_work_orders() -> dict:
    now = datetime.now(timezone.utc)
    reminded = 0
    escalated = 0

    with db_session() as db:
        stale = (
            db.query(WorkOrder)
            .filter(WorkOrder.status == "sent", WorkOrder.dispatched_at.isnot(None))
            .all()
        )
        for wo in stale:
            dispatched = wo.dispatched_at
            if dispatched.tzinfo is None:
                dispatched = dispatched.replace(tzinfo=timezone.utc)
            age = now - dispatched

            if age > timedelta(hours=4):
                escalated += 1
                logger.warning("Escalating work_order=%s (crew=%s) — no reply in %s", wo.id, wo.assigned_crew_id, age)
            elif age > timedelta(hours=2) and wo.retry_count == 0:
                reminded += 1
                crew = db.get(User, wo.assigned_crew_id) if wo.assigned_crew_id else None
                if crew and crew.phone_number:
                    body = f"Reminder: Work order {wo.id} still pending. Reply DONE when fixed."
                    try:
                        send_whatsapp(crew.phone_number, body)
                        wo.retry_count += 1
                    except Exception as e:
                        logger.error("Reminder send failed: %s", e)

    return {"reminded": reminded, "escalated": escalated}
