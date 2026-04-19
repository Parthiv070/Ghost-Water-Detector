from pydantic import BaseModel


class TypeStats(BaseModel):
    count: int
    resolved: int
    avg_response_min: float
    total_loss_lpd: int


class ZoneStats(BaseModel):
    count: int
    resolved: int
    loss_lpd: int


class HourBucket(BaseModel):
    hour: str
    anomalies: int


class SegmentStat(BaseModel):
    segment_id: str
    anomalies: int
    loss_lpd: int


class Summary(BaseModel):
    total_anomalies: int
    detected_today: int
    resolved_today: int
    resolution_rate: str
    avg_response_time_min: float
    total_loss_prevented_liters: int
    total_loss_prevented_currency: str


class DashboardResponse(BaseModel):
    period: str
    summary: Summary
    by_type: dict[str, TypeStats]
    by_zone: dict[str, ZoneStats]
    hourly_trend: list[HourBucket]
    top_leaky_segments: list[SegmentStat]


class ExportFilters(BaseModel):
    zone: str | None = None
    nrw_type: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    status: str | None = None


class ExportRequest(BaseModel):
    filters: ExportFilters
