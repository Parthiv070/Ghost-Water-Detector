from datetime import datetime
from decimal import Decimal
from sqlalchemy import String, Integer, DateTime, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func
from ..database import Base


class BaselineStats(Base):
    __tablename__ = "baseline_stats"
    __table_args__ = (UniqueConstraint("zone", "sensor_id", name="uq_baseline_zone_sensor"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    zone: Mapped[str] = mapped_column(String(10), nullable=False)
    sensor_id: Mapped[str] = mapped_column(String(10), nullable=False)
    ewma_pressure: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    ewma_std_dev: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    sample_count: Mapped[int] = mapped_column(Integer, default=0)
    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
