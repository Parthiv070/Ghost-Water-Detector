"""
Anomaly detection routes - CSV upload, detection, and retrieval
"""
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from sqlalchemy.orm import Session
from typing import List
import csv
import io
from datetime import datetime
from pydantic import ValidationError
import logging

from backend.models.schemas import PressureReadingCreate, AnomalyResponse, CSVUploadResponse
from backend.models.database import get_db, PressureReading, Anomaly
from backend.services.anomaly_detector import AnomalyDetector

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/anomalies", tags=["anomalies"])

@router.post("/upload", response_model=CSVUploadResponse)
async def upload_pressure_data(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
) -> CSVUploadResponse:
    """
    Upload CSV file with pressure readings and detect anomalies
    
    CSV Format Expected:
    zone, sensor_id, pressure_bar, flow_lpm, expected_pressure_bar, timestamp
    """
    try:
        # Read CSV file
        contents = await file.read()
        csv_text = contents.decode('utf-8')
        csv_reader = csv.DictReader(io.StringIO(csv_text))
        
        readings = []
        anomalies_detected = []
        
        detector = AnomalyDetector()
        
        for row in csv_reader:
            try:
                # Skip empty rows
                if not row or all(v is None or v == '' for v in row.values()):
                    continue
                
                # Parse CSV row with better error handling
                reading_data = PressureReadingCreate(
                    zone=str(row['zone']).strip().upper(),
                    sensor_id=int(row['sensor_id']),
                    pressure_bar=float(row['pressure_bar']),
                    flow_lpm=float(row['flow_lpm']),
                    expected_pressure_bar=float(row['expected_pressure_bar']),
                    timestamp=datetime.fromisoformat(row['timestamp'].strip())
                )
                
                # Create reading in database
                reading = PressureReading(**reading_data.dict())
                db.add(reading)
                readings.append(reading)
                
                # Detect anomalies
                detection = detector.detect_anomalies({
                    'zone': reading_data.zone,
                    'sensor_id': reading_data.sensor_id,
                    'pressure_bar': reading_data.pressure_bar,
                    'expected_pressure_bar': reading_data.expected_pressure_bar,
                    'timestamp': reading_data.timestamp.isoformat(),
                    'demand_peak_flag': reading_data.demand_peak_flag
                })
                
                if detection['is_anomaly']:
                    # Create anomaly record
                    anomaly = Anomaly(
                        zone=reading_data.zone,
                        sensor_id=reading_data.sensor_id,
                        anomaly_type="burst",  # Default to burst, will be classified by ML in Phase 2.5
                        severity_score=float(detection['severity_score']),
                        latitude=0.0,  # Will be set by localization engine
                        longitude=0.0,  # Will be set by localization engine
                        segment_id=None,  # Will be set by localization engine
                        estimated_loss_lpd=0.0,  # Will be calculated by volume loss service
                        detected_at=reading_data.timestamp
                    )
                    db.add(anomaly)
                    anomalies_detected.append(anomaly)
            
            except (ValueError, KeyError, ValidationError) as e:
                # Log but skip malformed rows
                logger.debug(f"Skipping malformed row: {row} - Error: {str(e)}")
                continue
        
        # Commit all changes
        db.commit()
        
        return CSVUploadResponse(
            status="success",
            total_readings=len(readings),
            anomalies_detected=len(anomalies_detected),
            message=f"Uploaded {len(readings)} readings, detected {len(anomalies_detected)} anomalies"
        )
    
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail=f"CSV upload failed: {str(e)}"
        )


@router.get("/", response_model=List[AnomalyResponse])
async def get_anomalies(
    zone: str = None,
    severity_min: float = 0.0,
    limit: int = 100,
    db: Session = Depends(get_db)
) -> List[AnomalyResponse]:
    """
    Retrieve detected anomalies with optional filtering
    """
    try:
        query = db.query(Anomaly)
        
        if zone:
            query = query.filter(Anomaly.zone == zone.upper())
        
        if severity_min > 0:
            query = query.filter(Anomaly.severity_score >= severity_min)
        
        anomalies = query.order_by(Anomaly.detected_at.desc()).limit(limit).all()
        
        result = []
        for a in anomalies:
            result.append(AnomalyResponse(
                anomaly_id=a.anomaly_id,
                zone=a.zone,
                sensor_id=a.sensor_id,
                anomaly_type=a.anomaly_type,
                severity_score=a.severity_score,
                latitude=a.latitude,
                longitude=a.longitude,
                segment_id=a.segment_id,
                estimated_loss_lpd=a.estimated_loss_lpd,
                detected_at=a.detected_at
            ))
        
        return result
    except Exception as e:
        logger.error(f"Error retrieving anomalies: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error retrieving anomalies: {str(e)}")


@router.get("/{anomaly_id}", response_model=AnomalyResponse)
async def get_anomaly(
    anomaly_id: int,
    db: Session = Depends(get_db)
) -> AnomalyResponse:
    """
    Get specific anomaly details
    """
    anomaly = db.query(Anomaly).filter(Anomaly.anomaly_id == anomaly_id).first()
    
    if not anomaly:
        raise HTTPException(status_code=404, detail="Anomaly not found")
    
    return AnomalyResponse(
        anomaly_id=anomaly.anomaly_id,
        zone=anomaly.zone,
        sensor_id=anomaly.sensor_id,
        anomaly_type=anomaly.anomaly_type,
        severity_score=anomaly.severity_score,
        latitude=anomaly.latitude,
        longitude=anomaly.longitude,
        segment_id=anomaly.segment_id,
        estimated_loss_lpd=anomaly.estimated_loss_lpd,
        detected_at=anomaly.detected_at
    )
