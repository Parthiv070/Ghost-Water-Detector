import uuid
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict


class AnomalyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    timestamp: datetime
    zone: str
    sensor_id: str
    detected_at: datetime
    pressure_value: Decimal
    baseline_pressure: Decimal | None = None
    z_score: Decimal | None = None
    severity_score: Decimal | None = None
    pressure_rate_of_change: Decimal | None = None
    nrw_type: str | None = None
    confidence_score: Decimal | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    segment_id: str | None = None
    nearby_segments: list | dict | None = None
    estimated_loss_lpd: int | None = None
    status: str
    warnings: list | dict | None = None
    created_at: datetime


class AnomalyList(BaseModel):
    total_count: int
    filtered_count: int
    anomalies: list[AnomalyOut]
    page: int
    total_pages: int


class UploadResponse(BaseModel):
    job_id: str
    status: str
    message: str
    data_points: int


class UploadError(BaseModel):
    detail: str
    errors: list[str] = Field(default_factory=list)


class PredictRequest(BaseModel):
    timestamp: datetime | None = None
    zone: str
    sensor_id: str
    segment_id: str | None = None
    latitude: float
    longitude: float
    pressure_bar: float
    flow_lpm: float
    expected_pressure_bar: float | None = None
    expected_flow_lpm: float | None = None
    pressure_diff: float | None = None
    flow_diff: float | None = None
    demand_factor: float | None = None
    is_peak_hour: int | None = None
    anomaly: int = Field(default=1, description="1 = known anomalous reading; 0 = normal")
    persist: bool = Field(default=True, description="If true and nrw_type != 'none', insert Anomaly row")


class PredictResponse(BaseModel):
    nrw_type: str
    mapped_nrw_type: str | None = None
    confidence: float
    probabilities: dict[str, float]
    features_used: dict[str, float]
    latitude: float | None = None
    longitude: float | None = None
    zone: str | None = None
    sensor_id: str | None = None
    segment_id: str | None = None
    anomaly_id: uuid.UUID | None = None
    persisted: bool = False
    dispatched: bool = False
    work_order_id: uuid.UUID | None = None
    crew_id: int | None = None
    crew_name: str | None = None
    crew_phone: str | None = None
    dispatch_error: str | None = None


class DispatchRequest(BaseModel):
    crew_id: int
    priority: str | None = None


class DispatchResponse(BaseModel):
    work_order_id: uuid.UUID
    status: str
    message: str
    estimated_send_time_sec: int = 2
