"""
Anomaly Detection Engine
Uses EWMA baseline and Z-score threshold
"""
import numpy as np
import pandas as pd
from collections import defaultdict
from datetime import datetime, timedelta

class AnomalyDetector:
    """Real-time anomaly detection for pressure readings"""
    
    def __init__(self, ewma_alpha=0.15, z_score_threshold=3.0, pressure_drop_threshold=0.20):
        """
        Initialize detector
        ewma_alpha: smoothing factor for EWMA (0-1, higher = more weight to recent)
        z_score_threshold: standard deviations threshold for anomaly
        pressure_drop_threshold: percentage drop threshold
        """
        self.ewma_alpha = ewma_alpha
        self.z_score_threshold = z_score_threshold
        self.pressure_drop_threshold = pressure_drop_threshold
        
        # Store baselines per zone-sensor-hour combination
        self.ewma_baselines = defaultdict(lambda: {})
        self.std_devs = defaultdict(lambda: {})
        
    def calculate_ewma_baseline(self, readings_df):
        """
        Calculate EWMA baseline from historical readings
        readings_df: DataFrame with columns [timestamp, zone, sensor_id, pressure_bar, hour]
        """
        for (zone, sensor_id, hour), group in readings_df.groupby(['zone', 'sensor_id', 'hour']):
            pressures = group['pressure_bar'].values
            
            if len(pressures) > 0:
                # Calculate EWMA
                ewma = pressures[0]
                for p in pressures[1:]:
                    ewma = self.ewma_alpha * p + (1 - self.ewma_alpha) * ewma
                
                self.ewma_baselines[(zone, sensor_id, hour)] = ewma
                self.std_devs[(zone, sensor_id, hour)] = np.std(pressures)
    
    def detect_anomalies(self, reading):
        """
        Detect anomaly in a single reading
        reading: dict with {zone, sensor_id, pressure_bar, expected_pressure_bar, timestamp, demand_peak_flag}
        Returns: {is_anomaly, severity_score, z_score}
        """
        zone = reading['zone']
        sensor_id = reading['sensor_id']
        pressure = reading['pressure_bar']
        expected_pressure = reading['expected_pressure_bar']
        timestamp = datetime.fromisoformat(reading['timestamp'])
        hour = timestamp.hour
        demand_peak_flag = reading.get('demand_peak_flag', False)
        
        # Don't alert during morning peak (6-9 AM)
        if demand_peak_flag or hour in [6, 7, 8, 9]:
            return {'is_anomaly': False, 'severity_score': 0, 'z_score': 0, 'reason': 'morning_peak'}
        
        # Get baseline and std dev
        key = (zone, sensor_id, hour)
        baseline = self.ewma_baselines.get(key, expected_pressure)
        std_dev = self.std_devs.get(key, 0.1)
        
        # Calculate Z-score
        z_score = (pressure - baseline) / std_dev if std_dev > 0 else 0
        
        # Check thresholds
        is_anomaly = abs(z_score) > self.z_score_threshold
        
        # Also check pressure drop
        pressure_drop_pct = max(0, (baseline - pressure) / baseline) if baseline > 0 else 0
        if pressure_drop_pct > self.pressure_drop_threshold:
            is_anomaly = True
        
        # Calculate severity (0-1)
        severity = min(1.0, (abs(z_score) / self.z_score_threshold))
        severity = max(severity, pressure_drop_pct)
        
        return {
            'is_anomaly': is_anomaly,
            'severity_score': float(severity),
            'z_score': float(z_score),
            'baseline': float(baseline),
            'pressure_drop_pct': float(pressure_drop_pct),
            'reason': 'z_score' if abs(z_score) > self.z_score_threshold else 'pressure_drop'
        }

# Singleton instance
detector = AnomalyDetector()
