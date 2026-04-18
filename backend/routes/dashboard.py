"""
Dashboard routes - KPI cards, summary statistics, and analytics
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timedelta
from typing import List
import logging

from backend.models.schemas import DashboardSummary
from backend.models.database import get_db, Anomaly, PressureReading, WorkOrder

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

@router.get("/summary", response_model=DashboardSummary)
async def get_dashboard_summary(
    hours: int = 24,
    db: Session = Depends(get_db)
) -> DashboardSummary:
    """
    Get dashboard summary with KPI metrics
    """
    try:
        # Calculate time range
        now = datetime.utcnow()
        time_range = now - timedelta(hours=hours)
        
        # Query metrics
        total_anomalies = db.query(func.count(Anomaly.anomaly_id)).filter(
            Anomaly.detected_at >= time_range
        ).scalar() or 0
        
        critical_anomalies = db.query(func.count(Anomaly.anomaly_id)).filter(
            Anomaly.detected_at >= time_range,
            Anomaly.severity_score >= 7.0
        ).scalar() or 0
        
        total_loss = db.query(func.sum(Anomaly.estimated_loss_lpd)).filter(
            Anomaly.detected_at >= time_range
        ).scalar() or 0.0
        
        # Get anomalies by zone
        zone_anomalies = db.query(
            Anomaly.zone,
            func.count(Anomaly.anomaly_id).label('count')
        ).filter(
            Anomaly.detected_at >= time_range
        ).group_by(Anomaly.zone).all()
        
        zone_stats = {zone if zone else 'UNKNOWN': count for zone, count in zone_anomalies}
        
        # Get anomalies by type
        type_anomalies = db.query(
            Anomaly.anomaly_type,
            func.count(Anomaly.anomaly_id).label('count')
        ).filter(
            Anomaly.detected_at >= time_range
        ).group_by(Anomaly.anomaly_type).all()
        
        type_stats = {atype if atype else 'unknown': count for atype, count in type_anomalies}
        
        # Get work orders status
        pending_orders = db.query(func.count(WorkOrder.work_order_id)).filter(
            WorkOrder.status == "pending"
        ).scalar() or 0
        
        completed_orders = db.query(func.count(WorkOrder.work_order_id)).filter(
            WorkOrder.status == "completed"
        ).scalar() or 0
        
        return DashboardSummary(
            total_anomalies=int(total_anomalies),
            critical_count=int(critical_anomalies),
            estimated_daily_loss_liters=float(total_loss),
            pending_work_orders=int(pending_orders),
            completed_work_orders=int(completed_orders),
            zone_distribution=zone_stats,
            type_distribution=type_stats,
            last_update=now
        )
    except Exception as e:
        logger.error(f"Error getting dashboard summary: {str(e)}", exc_info=True)
        # Return default values on error
        return DashboardSummary(
            total_anomalies=0,
            critical_count=0,
            estimated_daily_loss_liters=0.0,
            pending_work_orders=0,
            completed_work_orders=0,
            zone_distribution={},
            type_distribution={},
            last_update=datetime.utcnow()
        )


@router.get("/anomalies-timeseries")
async def get_anomalies_timeseries(
    zone: str = None,
    hours: int = 24,
    interval_minutes: int = 60,
    db: Session = Depends(get_db)
):
    """
    Get anomalies over time for charts
    """
    now = datetime.utcnow()
    time_range = now - timedelta(hours=hours)
    
    query = db.query(Anomaly).filter(Anomaly.detected_at >= time_range)
    
    if zone:
        query = query.filter(Anomaly.zone == zone.upper())
    
    anomalies = query.order_by(Anomaly.detected_at).all()
    
    # Group by time interval
    timeseries = {}
    for anomaly in anomalies:
        # Round down to nearest interval
        interval_key = anomaly.detected_at.replace(
            minute=(anomaly.detected_at.minute // interval_minutes) * interval_minutes,
            second=0,
            microsecond=0
        )
        
        if interval_key not in timeseries:
            timeseries[interval_key] = {'count': 0, 'severity': 0.0}
        
        timeseries[interval_key]['count'] += 1
        timeseries[interval_key]['severity'] += anomaly.severity_score
    
    # Convert to list format
    result = [
        {
            'timestamp': ts.isoformat(),
            'anomaly_count': data['count'],
            'avg_severity': data['severity'] / data['count'] if data['count'] > 0 else 0
        }
        for ts, data in sorted(timeseries.items())
    ]
    
    return result


@router.get("/zone-map-data")
async def get_zone_map_data(
    zone: str = None,
    hours: int = 24,
    db: Session = Depends(get_db)
):
    """
    Get anomaly locations for map display
    """
    now = datetime.utcnow()
    time_range = now - timedelta(hours=hours)
    
    query = db.query(Anomaly).filter(Anomaly.detected_at >= time_range)
    
    if zone:
        query = query.filter(Anomaly.zone == zone.upper())
    
    anomalies = query.all()
    
    # Format for map display
    markers = []
    for anomaly in anomalies:
        severity_level = 'critical' if anomaly.severity_score >= 7.0 else 'warning' if anomaly.severity_score >= 5.0 else 'info'
        
        markers.append({
            'id': anomaly.anomaly_id,
            'lat': anomaly.latitude,
            'lng': anomaly.longitude,
            'zone': anomaly.zone,
            'type': anomaly.anomaly_type,
            'severity': anomaly.severity_score,
            'severity_level': severity_level,
            'loss_liters': anomaly.estimated_loss_lpd,
            'segment': anomaly.segment_id,
            'detected_at': anomaly.detected_at.isoformat()
        })
    
    return markers
