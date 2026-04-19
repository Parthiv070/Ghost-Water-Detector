# COMPLETE BUILD GUIDE - GHOST WATER DETECTOR

## System Implementation Status & Next Steps

### ✅ COMPLETED COMPONENTS

1. **Project Structure**
   - Backend folder with FastAPI setup
   - Frontend folder with React structure
   - Docker compose configured
   - Requirements.txt with all dependencies

2. **Database Layer**
   - SQLAlchemy models for all entities
   - Connection pooling configured
   - Database URL and migrations setup

3. **Configuration**
   - Settings management (config.py)
   - Environment variable handling
   - JWT, Redis, Twilio configuration

### 🔧 IN PROGRESS - NEED COMPLETION

#### **1. ML Pipeline Services** (CRITICAL)
Files to complete:
- `backend/app/services/anomaly_detection.py` - EWMA baseline + Z-score detection
- `backend/app/services/classification.py` - Random Forest type classifier
- `backend/app/services/localization.py` - 50m segment mapping
- `backend/app/services/volume_calculator.py` - Loss quantification

Key Logic:
```python
# Anomaly Detection
1. Calculate EWMA baseline per sensor
2. Compute Z-score: (current - baseline) / std_dev
3. Filter morning peak (6-9 AM)
4. Return anomalies with severity

# Classification
1. Extract 7-8 features from anomaly
2. Load Random Forest model from pickle
3. Predict: burst/seepage/illegal_tap
4. Return with confidence score

# Localization  
1. Use adjacent sensor correlations
2. Map to 50m segment GIS grid
3. Return GPS coordinates + segment_id

# Volume Loss
1. Apply base loss factor by type
2. Adjust by pressure ratio
3. Return L/day estimate
```

#### **2. API Routes** (CRITICAL)
Files to complete:
- `backend/app/routes/anomalies.py` - Upload, detect, classify
- `backend/app/routes/dispatch.py` - Crew dispatch logic
- `backend/app/routes/webhooks.py` - Twilio WhatsApp replies
- `backend/app/routes/dashboard.py` - KPI endpoints

#### **3. Frontend Components** (HIGH PRIORITY)
- Dashboard with Leaflet map
- Dispatch console
- History table with filters
- Real-time WebSocket updates
- Authentication pages

#### **4. Utilities & Middleware**
- Security (JWT, password hashing)
- Rate limiting
- Redis client
- Logging
- Exception handling
- Audit logging

---

## CRITICAL IMPLEMENTATION STEPS

### STEP 1: Create ML Model Artifacts
Before running the system, generate trained models:

```bash
cd backend/app/ml_model
python train.py  # Trains and saves:
  - classifier_rf.pkl (Random Forest)
  - scaler.pkl (StandardScaler)
  - baseline_stats.pkl (EWMA baseline)
```

### STEP 2: Database Setup
```bash
# Create PostgreSQL database
createdb ghostwater

# Run migrations
cd backend
alembic upgrade head
```

### STEP 3: Create Demo User & Data
```bash
# Run initialization script
python scripts/init_demo_data.py
```

### STEP 4: Start Services
```bash
# Terminal 1: Backend
cd backend
uvicorn app.main:app --reload --port 8000

# Terminal 2: Frontend
cd frontend
npm install && npm run dev

# Terminal 3: Celery Worker (background tasks)
cd backend
celery -A app.workers.celery_app worker --loglevel=info
```

### STEP 5: Test Endpoints
```bash
# Health check
curl http://localhost:8000/api/health

# Login
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"engineer","password":"password"}'

# Upload CSV
curl -X POST http://localhost:8000/api/anomalies/upload \
  -H "Authorization: Bearer {token}" \
  -F "file=@sample_pressure.csv"
```

---

## WHAT EACH FILE NEEDS TO CONTAIN

### Backend Files to Build

#### `backend/app/utils/security.py`
```
- verify_password(plain, hashed) -> bool
- hash_password(password) -> str
- create_access_token(user_id, role) -> str, expires_in
- create_refresh_token(user_id) -> str
- decode_token(token) -> dict
```

#### `backend/app/utils/redis_client.py`
```
- RedisClient class
- get_redis() -> Redis connection
- Methods: get, set, delete, incr, expire
```

#### `backend/app/utils/logger.py`
```
- setup_logger(name) -> Logger
- Structured logging with context
```

#### `backend/app/utils/exceptions.py`
```
- APIException(detail, status_code, error_code)
- Custom exceptions for different scenarios
```

#### `backend/app/services/anomaly_detection.py`
```
class AnomalyDetector:
  - calculate_ewma_baseline(sensor_readings)
  - detect_anomalies(readings, baseline)
  - filter_morning_peak(anomalies)
  - compute_severity(z_score, pressure_drop)
```

#### `backend/app/services/classification.py`
```
class TypeClassifier:
  - load_model()
  - extract_features(anomaly, adjacent_sensors)
  - predict(features) -> (type, confidence)
  - get_confidence_label(confidence)
```

#### `backend/app/services/localization.py`
```
class Localizer:
  - load_gis_data()
  - correlate_sensors(anomaly, adjacent_sensors)
  - map_to_segment(pressure_wave_source)
  - get_nearby_segments(location)
```

#### `backend/app/services/volume_calculator.py`
```
class VolumeCalculator:
  - calculate_loss(anomaly_type, pressure_ratio, duration)
  - get_base_loss_factor(nrw_type)
  - estimate_daily_loss(pressure, expected_pressure, type)
```

#### `backend/app/services/twilio_service.py`
```
class TwilioDispatcher:
  - send_whatsapp(phone, message_dict) -> message_id
  - format_dispatch_message(anomaly, crew)
  - handle_rate_limiting()
  - retry_failed_message()
```

#### `backend/app/services/ingestion_service.py`
```
class CSVIngestionService:
  - parse_csv(file) -> DataFrame
  - validate_schema(df)
  - interpolate_missing_values(df)
  - normalize_pressures(df)
  - store_to_db(df, db_session)
```

#### `backend/app/routes/anomalies.py`
```
Endpoints:
- POST /upload - CSV upload and processing
- GET / - Query anomalies with filters
- GET /{anomaly_id} - Get anomaly details
- GET /statistics - Zone-wise statistics
```

#### `backend/app/routes/dispatch.py`
```
Endpoints:
- POST /{anomaly_id}/dispatch - Send WhatsApp
- GET /work-orders - List work orders
- POST /{work_order_id}/acknowledge - Crew acknowledgement
- PUT /{work_order_id}/status - Update status
```

#### `backend/app/routes/webhooks.py`
```
Endpoints:
- POST /whatsapp-reply - Receive crew replies
- POST /twilio-status - Message delivery status
```

#### `backend/app/routes/dashboard.py`
```
Endpoints:
- GET /summary - KPI summary
- GET /zone-stats - Zone-wise metrics
- GET /hourly-trend - Time-series data
- GET /top-segments - Leaky segments
- POST /export/csv - CSV export
```

### Frontend Files to Build

#### `frontend/src/pages/Dashboard.jsx`
```
- Leaflet map with anomaly pins
- Color-coded by type (burst/seepage/illegal)
- Real-time marker updates via WebSocket
- Click handler to show anomaly details
```

#### `frontend/src/pages/DispatchConsole.jsx`
```
- List of active anomalies
- Crew selection dropdown
- Preview WhatsApp message
- Send button
- Confirmation modal
```

#### `frontend/src/pages/History.jsx`
```
- Filterable table of resolved anomalies
- Columns: timestamp, type, zone, loss, crew, repair_time
- Date range filter
- CSV export button
```

#### `frontend/src/components/AnomalyMap.jsx`
```
- Leaflet map component
- Render markers for anomalies
- Color legend
- Zoom/pan controls
```

#### `frontend/src/components/KPIDashboard.jsx`
```
- Active anomaly count (real-time)
- Total loss (today, weekly)
- Resolution rate
- Zone-wise distribution
```

#### `frontend/src/api/anomaliesApi.js`
```
- getAnomalies(filters)
- getAnomalyDetails(id)
- uploadCSV(file)
- dispatchCrew(anomalyId, crewId)
- getStatistics()
```

---

## FILE IMPLEMENTATION ORDER

### Phase 1: Core Infrastructure (Foundation)
1. `backend/app/utils/security.py` - JWT, passwords
2. `backend/app/utils/redis_client.py` - Caching
3. `backend/app/utils/logger.py` - Logging
4. `backend/app/utils/exceptions.py` - Error handling
5. `backend/app/middleware/rate_limit.py` - Rate limiting

### Phase 2: ML Services (Brain)
1. `backend/app/services/ingestion_service.py` - Data loading
2. `backend/app/services/anomaly_detection.py` - Detection
3. `backend/app/services/classification.py` - Classification
4. `backend/app/services/localization.py` - Mapping
5. `backend/app/services/volume_calculator.py` - Quantification

### Phase 3: Dispatch Services (Action)
1. `backend/app/services/twilio_service.py` - WhatsApp
2. `backend/app/services/dispatch_service.py` - Work orders
3. `backend/app/routes/dispatch.py` - Dispatch endpoints
4. `backend/app/routes/webhooks.py` - Crew replies

### Phase 4: API Routes (Interface)
1. `backend/app/routes/anomalies.py` - Anomaly endpoints
2. `backend/app/routes/dashboard.py` - Analytics
3. All route schemas

### Phase 5: Frontend (UI)
1. Authentication pages
2. Dashboard + map
3. Dispatch console
4. History table
5. Real-time updates

---

## KEY ALGORITHMS & FORMULAS

### EWMA Baseline Calculation
```
ewma_new = alpha * pressure_current + (1 - alpha) * ewma_previous
where alpha = 0.15 (configured in settings)
```

### Anomaly Z-Score
```
z_score = (pressure_current - ewma_baseline) / std_dev
threshold = 3.0 (3 standard deviations)
```

### Pressure Drop Rate
```
rate = (pressure_now - pressure_5min_ago) / 5 minutes
threshold_burst = -0.15 bar/min
threshold_seepage = -0.05 bar/min
```

### Loss Volume Estimation
```
base_loss_factor:
  - Burst: 4000 L/day
  - Seepage: 1500 L/day
  - Illegal tap: 800 L/day

adjusted_loss = base_loss_factor × (current_pressure / expected_pressure)
```

### Morning Peak Filter
```
if hour in [6, 7, 8, 9]:
    skip anomaly detection
```

---

## TESTING CHECKLIST

```
✓ Database connection works
✓ JWT token generation and validation
✓ CSV upload and parsing
✓ Anomaly detection accuracy >80%
✓ Classification accuracy >75%
✓ Localization to 50m segments
✓ WhatsApp dispatch message format
✓ Crew reply webhook processing
✓ Dashboard KPI calculation
✓ Rate limiting enforcement
✓ Error handling for all edge cases
✓ API response times <1s
✓ Frontend loads and authenticates
✓ Map renders correctly
✓ Real-time updates via WebSocket
✓ CSV export functionality
```

---

## DEPLOYMENT CHECKLIST

Before production deployment:

```
✓ Environment variables set in .env
✓ PostgreSQL database created and migrated
✓ Redis running
✓ Celery worker configured
✓ Twilio credentials verified
✓ WhatsApp phone numbers verified
✓ CORS origins configured
✓ HTTPS enabled
✓ Database backups automated
✓ Error logging to Sentry/equivalent
✓ APM monitoring setup
✓ Health check endpoints working
✓ Load testing passed
✓ Security audit completed
```

---

## QUICK START AFTER COMPLETION

```bash
# 1. Setup environment
cp backend/.env.example backend/.env
# Edit .env with your Twilio, PostgreSQL, Redis credentials

# 2. Install dependencies
cd backend && pip install -r requirements.txt
cd ../frontend && npm install

# 3. Initialize database
cd backend
python -m alembic upgrade head

# 4. Start services
# Terminal 1
python -m uvicorn app.main:app --reload

# Terminal 2
cd ../frontend && npm run dev

# Terminal 3
celery -A app.workers.celery_app worker

# 5. Access
Browser: http://localhost:5173/login
API Docs: http://localhost:8000/docs
```

---

## PRODUCTION DEPLOYMENT

```bash
# Build Docker image
docker build -t ghost-water-detector:latest -f backend/Dockerfile .

# Deploy to Railway
railway up

# Or Vercel (frontend only)
cd frontend && vercel deploy --prod
```

---

This guide provides everything needed to complete the project!
