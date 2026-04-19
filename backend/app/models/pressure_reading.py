from datetime import datetime
from decimal import Decimal
from sqlalchemy import String, Integer, Boolean, DateTime, Numeric, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func
from ..database import Base


class PressureReading(Base):
    __tablename__ = "pressure_readings"
    __table_args__ = (
        UniqueConstraint("timestamp", "sensor_id", name="uq_reading_timestamp_sensor"),
        Index("idx_timestamp_zone", "timestamp", "zone"),
        Index("idx_sensor_id", "sensor_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    zone: Mapped[str] = mapped_column(String(10), nullable=False)
    sensor_id: Mapped[str] = mapped_column(String(10), nullable=False)
    pressure_bar: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    flow_lpm: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False, default=0)
    expected_pressure_bar: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    segment_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    demand_peak_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    interpolated: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
