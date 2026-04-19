import uuid
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict


class WorkOrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    anomaly_id: uuid.UUID
    anomaly_type: str | None = None
    zone: str | None = None
    segment_id: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    assigned_crew_id: int | None = None
    crew_name: str | None = None
    crew_phone: str | None = None
    dispatched_at: datetime | None = None
    status: str
    message_id: str | None = None
    acknowledged_at: datetime | None = None
    resolved_at: datetime | None = None
    crew_response: str | None = None
    repair_time_minutes: int | None = None
    estimated_loss_lpd: int | None = None
    created_at: datetime
    whatsapp_preview: str | None = None


class WorkOrderList(BaseModel):
    total_count: int
    work_orders: list[WorkOrderOut]


class AcknowledgeRequest(BaseModel):
    status_update: str | None = None


class AcknowledgeResponse(BaseModel):
    work_order_id: uuid.UUID
    status: str
    acknowledged_at: datetime
