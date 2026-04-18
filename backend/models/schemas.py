"""
Pydantic schemas for request/response validation
"""
from pydantic import BaseModel, EmailStr, Field
from datetime import datetime
from typing import Optional, List
from enum import Enum

# --- Authentication Schemas ---
class UserLogin(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int

# --- Pressure Reading Schemas ---
class PressureReadingCreate(BaseModel):
    zone: str
    sensor_id: int
    pressure_bar: float
    flow_lpm: float
    expected_pressure_bar: float
    temperature_celsius: Optional[float] = None
    timestamp: datetime
    demand_peak_flag: bool = False

class PressureReadingResponse(PressureReadingCreate):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# --- Anomaly Schemas ---
class AnomalyCreate(BaseModel):
    zone: str
    sensor_id: str
    anomaly_type: str  # burst, seepage, illegal_tap, meter_tamper
    severity_score: float = Field(..., ge=0, le=1)
    latitude: float
    longitude: float
    segment_id: Optional[str] = None
    pressure_at_detection: float
    expected_pressure: float
    estimated_loss_lpd: int = 0
    confidence_score: float = Field(default=0.5, ge=0, le=1)

class AnomalyUpdate(BaseModel):
    anomaly_type: Optional[str] = None
    severity_score: Optional[float] = None
    estimated_loss_lpd: Optional[int] = None
    status: Optional[str] = None
    segment_id: Optional[str] = None

class AnomalyResponse(BaseModel):
    """Response schema for anomaly data"""
    anomaly_id: Optional[int] = None
    zone: str
    sensor_id: int
    anomaly_type: str  # burst, seepage, illegal_tap, meter_tamper
    severity_score: float
    latitude: float
    longitude: float
    segment_id: Optional[str] = None
    estimated_loss_lpd: float = 0.0
    detected_at: datetime
    
    class Config:
        from_attributes = True

# --- Field Crew Schemas ---
class FieldCrewCreate(BaseModel):
    crew_id: str
    name: str
    phone_number: str
    zone_assigned: str
    location_lat: float
    location_lng: float

class FieldCrewResponse(FieldCrewCreate):
    id: int
    is_available: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

class FieldCrewWithDistance(FieldCrewResponse):
    distance_km: float
    eta_minutes: int

# --- Work Order Schemas ---
class WorkOrderCreate(BaseModel):
    anomaly_id: int
    crew_id: int
    assigned_operator_id: Optional[int] = None

class WorkOrderUpdate(BaseModel):
    status: Optional[str] = None
    crew_reply_message: Optional[str] = None

class WorkOrderResponse(BaseModel):
    id: int
    work_order_id: str
    anomaly_id: int
    crew_id: int
    status: str
    assigned_operator_id: Optional[int] = None
    whatsapp_message_id: Optional[str] = None
    dispatched_at: Optional[datetime] = None
    in_progress_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    crew_reply_message: Optional[str] = None
    crew_reply_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

# --- Dashboard Schemas ---
class DashboardSummary(BaseModel):
    total_anomalies: int
    critical_count: int
    estimated_daily_loss_liters: float
    pending_work_orders: int
    completed_work_orders: int
    zone_distribution: dict  # {"ZONE_A": 5, "ZONE_B": 3, ...}
    type_distribution: dict  # {"burst": 2, "seepage": 3, ...}
    last_update: datetime

class ZoneSummary(BaseModel):
    zone: str
    loss_liters: int
    anomaly_count: int
    nrw_percentage: float
    most_common_type: str

# --- CSV Upload Schemas ---
class CSVUploadResponse(BaseModel):
    status: str  # "processing", "success", "failed"
    job_id: str = "default"  # Simple identifier, can be timestamp-based
    message: str
    anomalies_detected: Optional[int] = None
    records_processed: Optional[int] = None
    total_readings: Optional[int] = None

# --- History/Export Schemas ---
class AnomalyHistoryQuery(BaseModel):
    zone: Optional[str] = None
    anomaly_type: Optional[str] = None
    status: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    limit: int = Field(default=100, le=1000)
    offset: int = Field(default=0, ge=0)

# --- Dispatch Schemas ---
class DispatchRequest(BaseModel):
    anomaly_id: int
    crew_id: int

class DispatchResponse(BaseModel):
    work_order_id: str
    status: str
    message_id: Optional[str] = None
    crew_name: str
    crew_phone: str
    message_text: str
    sent_at: datetime

# --- WhatsApp Webhook Schemas ---
class WhatsAppInboundMessage(BaseModel):
    From: str  # Sender phone number
    Body: str  # Message text
    MessageSid: str  # Twilio message ID
    Timestamp: str  # Unix timestamp
