import uuid
from datetime import datetime
from decimal import Decimal
from sqlalchemy import String, Integer, DateTime, Numeric, Boolean, Index, JSON, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from ..database import Base


class Anomaly(Base):
    __tablename__ = "anomalies"
    __table_args__ = (
        Index("idx_anomaly_status", "status"),
        Index("idx_anomaly_timestamp", "timestamp"),
        Index("idx_anomaly_zone", "zone"),
        Index("idx_anomaly_zone_status", "zone", "status"),
        Index("idx_anomaly_detected_at", "detected_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    zone: Mapped[str] = mapped_column(String(10), nullable=False)
    sensor_id: Mapped[str] = mapped_column(String(10), nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    pressure_value: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    baseline_pressure: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    z_score: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    severity_score: Mapped[Decimal | None] = mapped_column(Numeric(3, 2), nullable=True)
    pressure_rate_of_change: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)
    detected: Mapped[bool] = mapped_column(Boolean, default=False)
    nrw_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    confidence_score: Mapped[Decimal | None] = mapped_column(Numeric(3, 2), nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    segment_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    nearby_segments: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)
    estimated_loss_lpd: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="detected", nullable=False)
    warnings: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    work_orders = relationship("WorkOrder", back_populates="anomaly", cascade="all, delete-orphan")
