"""
Database configuration and SQLAlchemy setup
"""
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Boolean, Enum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship, Session
from datetime import datetime
import enum
import os

# Database setup
SQLALCHEMY_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./ghost_water_detector.db"
)

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in SQLALCHEMY_DATABASE_URL else {},
    echo=False
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Enums for anomaly types
class NRWType(str, enum.Enum):
    BURST = "burst"
    SEEPAGE = "slow_seepage"
    ILLEGAL_TAP = "illegal_tap"
    METER_TAMPER = "meter_tamper"
    NONE = "none"

class WorkOrderStatus(str, enum.Enum):
    DETECTED = "detected"
    CLASSIFIED = "classified"
    LOCALIZED = "localized"
    DISPATCHED = "dispatched"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CANCELLED = "cancelled"

# Database Models
class User(Base):
    """User authentication model"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    email = Column(String, unique=True, index=True)
    password_hash = Column(String)
    role = Column(String, default="operator")  # admin, operator, viewer
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    work_orders = relationship("WorkOrder", back_populates="assigned_operator")

class PressureReading(Base):
    """Raw pressure sensor readings"""
    __tablename__ = "pressure_readings"
    
    id = Column(Integer, primary_key=True, index=True)
    zone = Column(String, index=True)
    sensor_id = Column(String, index=True)
    pressure_bar = Column(Float)
    flow_lpm = Column(Float)
    expected_pressure_bar = Column(Float)
    temperature_celsius = Column(Float, nullable=True)
    timestamp = Column(DateTime, index=True)
    demand_peak_flag = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class Anomaly(Base):
    """Detected anomalies (water loss incidents)"""
    __tablename__ = "anomalies"
    
    id = Column(Integer, primary_key=True, index=True)
    anomaly_id = Column(String, unique=True, index=True)  # e.g., anom_001
    zone = Column(String, index=True)
    sensor_id = Column(String)
    anomaly_type = Column(Enum(NRWType), default=NRWType.NONE)
    severity_score = Column(Float, default=0.0)  # 0-1 scale
    latitude = Column(Float)
    longitude = Column(Float)
    segment_id = Column(String, nullable=True)  # e.g., SEG_647
    pressure_at_detection = Column(Float)
    expected_pressure = Column(Float)
    estimated_loss_lpd = Column(Integer, default=0)  # litres per day
    confidence_score = Column(Float, default=0.0)  # 0-1 scale
    status = Column(String, default="detected")  # detected, classified, dispatched, resolved
    detected_at = Column(DateTime, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    work_orders = relationship("WorkOrder", back_populates="anomaly")

class FieldCrew(Base):
    """Field service crews for water repair"""
    __tablename__ = "field_crews"
    
    id = Column(Integer, primary_key=True, index=True)
    crew_id = Column(String, unique=True, index=True)  # e.g., Crew_B3
    name = Column(String)
    phone_number = Column(String)  # +919999999999 format
    zone_assigned = Column(String)  # Z1, Z2, or Z3
    location_lat = Column(Float)
    location_lng = Column(Float)
    is_available = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    work_orders = relationship("WorkOrder", back_populates="crew")

class WorkOrder(Base):
    """Dispatch work orders sent to field crews"""
    __tablename__ = "work_orders"
    
    id = Column(Integer, primary_key=True, index=True)
    work_order_id = Column(String, unique=True, index=True)
    anomaly_id = Column(Integer, ForeignKey("anomalies.id"))
    crew_id = Column(Integer, ForeignKey("field_crews.id"))
    assigned_operator_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    whatsapp_message_id = Column(String, nullable=True)
    status = Column(Enum(WorkOrderStatus), default=WorkOrderStatus.DETECTED)
    
    dispatched_at = Column(DateTime, nullable=True)
    in_progress_at = Column(DateTime, nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    
    crew_reply_message = Column(String, nullable=True)
    crew_reply_at = Column(DateTime, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    anomaly = relationship("Anomaly", back_populates="work_orders")
    crew = relationship("FieldCrew", back_populates="work_orders")
    assigned_operator = relationship("User", back_populates="work_orders")

def get_db():
    """Dependency for getting DB session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    """Initialize database tables"""
    Base.metadata.create_all(bind=engine)
    print("✅ Database tables created successfully")
