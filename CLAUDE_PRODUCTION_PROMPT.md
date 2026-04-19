# PRODUCTION-READY CODE GENERATION PROMPT FOR CLAUDE
## Ghost Water Detector - Complete End-to-End Implementation

---

## SYSTEM CONTEXT

You are building **Ghost Water Detector**, a real-time water leak detection and dispatch system for municipal utilities. The system processes pressure sensor data in real-time, classifies leak types, localizes them to 50-meter segments, and dispatches field crews via WhatsApp.

**Deployment Target:** Production (Railway/Heroku backend, Vercel frontend)  
**Performance Requirements:** <1 second API response, <5ms ML prediction  
**Data Volume:** 24 sensors × 5-minute intervals = 6,912 daily readings  
**Concurrent Users:** 50 engineers + 100+ field crews  

---

## PART 1: SYSTEM ARCHITECTURE & COMPONENTS

### 1.1 Backend (FastAPI + PostgreSQL)

**Primary Responsibilities:**
- Ingest and validate pressure sensor CSV files
- Run anomaly detection (EWMA baseline + Z-score)
- Classify leak types (Random Forest ML model)
- Localize anomalies to 50m pipe segments (GIS correlation)
- Calculate daily water loss volume
- Send WhatsApp messages via Twilio API
- Persist all data to PostgreSQL
- Serve REST APIs for frontend

**Framework:** FastAPI (async, auto-documentation)  
**Database:** PostgreSQL (relational structure, JSON fields for flexibility)  
**Authentication:** JWT tokens (stateless, scalable)  
**Task Queue:** Celery + Redis (background jobs for anomaly detection)  

---

### 1.2 Frontend (React SPA)

**Primary Responsibilities:**
- Interactive Leaflet map showing anomalies with real-time markers
- Dashboard KPI cards (live metrics)
- Dispatch console (select crew, preview WhatsApp, send)
- Anomaly history table with filters (zone, type, date range)
- CSV export functionality
- Real-time status updates via WebSocket
- User authentication (login form)

**Framework:** React 18 + Vite  
**Styling:** Tailwind CSS (responsive, production-grade)  
**Mapping:** Leaflet.js + OpenStreetMap tiles  
**Real-time:** Socket.IO (WebSocket for live updates)  
**HTTP:** Axios with interceptors (auto-refresh token)  

---

### 1.3 ML Pipeline (Scikit-Learn + Pandas)

**Primary Responsibilities:**
- Calculate EWMA baseline per sensor + zone
- Detect anomalies (Z-score, pressure drop rate)
- Extract features from anomalies (7-8 features per sample)
- Run Random Forest inference (burst/seepage/illegal_tap)
- Return confidence scores

**Models Deployed:**
- `anomaly_detector.pkl` — Random Forest binary classifier (anomaly vs normal)
- `type_classifier.pkl` — Random Forest multiclass (burst/seepage/illegal_tap)
- `scaler.pkl` — StandardScaler for feature normalization
- `baseline_stats.pkl` — EWMA baseline + std_dev per zone

---

## PART 2: DATA MODELS & DATABASE SCHEMA

### 2.1 Core Tables

#### **users**
```sql
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    email VARCHAR(255) UNIQUE,
    role ENUM('admin', 'engineer', 'crew') NOT NULL,
    zone_assigned VARCHAR(10),  -- Z1, Z2, Z3 for crew
    phone_number VARCHAR(20),   -- Crew contact (for WhatsApp)
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
```

#### **pressure_readings**
```sql
CREATE TABLE pressure_readings (
    id SERIAL PRIMARY KEY,
    timestamp TIMESTAMP NOT NULL,
    zone VARCHAR(10) NOT NULL,
    sensor_id VARCHAR(10) NOT NULL,
    pressure_bar DECIMAL(5, 2) NOT NULL,
    flow_lpm DECIMAL(8, 2) NOT NULL,
    expected_pressure_bar DECIMAL(5, 2),
    latitude DECIMAL(9, 6) NOT NULL,
    longitude DECIMAL(9, 6) NOT NULL,
    segment_id VARCHAR(20),
    demand_peak_flag BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(timestamp, sensor_id)
);
CREATE INDEX idx_timestamp_zone ON pressure_readings(timestamp, zone);
CREATE INDEX idx_sensor_id ON pressure_readings(sensor_id);
```

#### **anomalies**
```sql
CREATE TABLE anomalies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp TIMESTAMP NOT NULL,
    zone VARCHAR(10) NOT NULL,
    sensor_id VARCHAR(10) NOT NULL,
    detected_at TIMESTAMP DEFAULT NOW(),
    pressure_value DECIMAL(5, 2) NOT NULL,
    baseline_pressure DECIMAL(5, 2),
    z_score DECIMAL(6, 2),
    severity_score DECIMAL(3, 2),  -- 0-1 scale
    pressure_rate_of_change DECIMAL(6, 4),
    detected BOOLEAN DEFAULT FALSE,
    nrw_type VARCHAR(20),  -- burst, seepage, illegal_tap, null if not classified
    confidence_score DECIMAL(3, 2),  -- ML confidence (0-1)
    latitude DECIMAL(9, 6),
    longitude DECIMAL(9, 6),
    segment_id VARCHAR(20),
    estimated_loss_lpd INTEGER,  -- Liters per day
    status VARCHAR(20) DEFAULT 'detected',  -- detected, classified, localized, dispatched, resolved
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX idx_anomaly_status ON anomalies(status);
CREATE INDEX idx_anomaly_timestamp ON anomalies(timestamp);
CREATE INDEX idx_anomaly_zone ON anomalies(zone);
```

#### **work_orders**
```sql
CREATE TABLE work_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    anomaly_id UUID REFERENCES anomalies(id) ON DELETE CASCADE,
    assigned_crew_id INTEGER REFERENCES users(id),
    dispatched_at TIMESTAMP,
    message_id VARCHAR(100),  -- Twilio message ID
    status VARCHAR(20) DEFAULT 'pending',  -- pending, sent, acknowledged, resolved, failed
    crew_response TEXT,  -- Crew's WhatsApp reply (e.g., "DONE")
    acknowledged_at TIMESTAMP,
    resolved_at TIMESTAMP,
    repair_time_minutes INTEGER,  -- resolved_at - dispatched_at
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX idx_work_order_status ON work_orders(status);
CREATE INDEX idx_work_order_crew ON work_orders(assigned_crew_id);
```

#### **baseline_stats** (Cached EWMA values)
```sql
CREATE TABLE baseline_stats (
    id SERIAL PRIMARY KEY,
    zone VARCHAR(10) NOT NULL,
    sensor_id VARCHAR(10) NOT NULL,
    ewma_pressure DECIMAL(5, 2),
    ewma_std_dev DECIMAL(5, 2),
    last_updated TIMESTAMP DEFAULT NOW(),
    UNIQUE(zone, sensor_id)
);
```

#### **audit_log** (For compliance)
```sql
CREATE TABLE audit_log (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    action VARCHAR(100),  -- "login", "dispatch", "export_csv", etc.
    details JSONB,  -- Flexible logging
    timestamp TIMESTAMP DEFAULT NOW()
);
```

---

## PART 3: EDGE CASES & ERROR HANDLING

### 3.1 Data Ingestion Edge Cases

**EC-3.1.1: Missing Sensor Readings**
- **Scenario:** A sensor fails to report for 15 minutes (3 missing 5-min intervals)
- **Handling:**
  - Forward-fill: Use last known pressure value (conservative, doesn't inflate anomalies)
  - Flag row: `interpolated = True` for filtering later
  - Alert monitoring: If sensor missing for >1 hour, trigger sensor health alert
- **Code:** Use pandas `fillna(method='ffill')` with limit=3

**EC-3.1.2: Out-of-Range Pressure Values**
- **Scenario:** Reading shows pressure = -5 bar (sensor malfunction) or 10 bar (impossible)
- **Range:** 0.5 bar (minimum, residual pressure) to 5.0 bar (normal max)
- **Handling:**
  - Log error: "Sensor S45 reported invalid pressure: -5 bar"
  - Skip row: Don't use for baseline/anomaly calculation
  - Alert: If >5% of readings invalid, flag sensor maintenance
- **Code:** Validate before inserting to DB: `if not (0.5 <= pressure <= 5.0): skip_row()`

**EC-3.1.3: Timestamp Misalignment or Duplicates**
- **Scenario:** Two readings at same timestamp for same sensor, or out-of-order timestamps
- **Handling:**
  - Deduplication: Keep first occurrence, log second as error
  - Sort by timestamp: Ensure chronological order before processing
  - Timezone normalization: Convert all to UTC
- **Code:** `df = df.drop_duplicates(subset=['timestamp', 'sensor_id'], keep='first').sort_values('timestamp')`

**EC-3.1.4: Empty or Corrupt CSV**
- **Scenario:** User uploads empty file, or file with wrong column names
- **Handling:**
  - Validate schema: Expected columns = [timestamp, zone, sensor_id, pressure_bar, ...]
  - If missing columns: Return 400 error with message "Missing required column: pressure_bar"
  - If 0 rows: Return 400 "CSV has no data rows"
  - If file size >100MB: Return 413 "File too large"
- **Code:** Check before processing: `if df.empty or set(required_cols) not in df.columns: raise ValidationError()`

**EC-3.1.5: Daylight Savings Time (DST) Transitions**
- **Scenario:** Spring forward (lose 1 hour) or fall back (gain 1 hour) causes timestamp inconsistency
- **Handling:**
  - Always work in UTC internally (store as UTC, convert to local only for display)
  - When parsing: `pd.to_datetime(df['timestamp'], utc=True)`
  - During DST switch: Accept missing/duplicate hour gracefully
- **Code:** Timezone-aware datetime operations

---

### 3.2 Anomaly Detection Edge Cases

**EC-3.2.1: Morning Peak False Positives**
- **Scenario:** 6-9 AM, pressure naturally drops 0.5-1.0 bar from normal, algorithm flags as anomaly
- **Expected:** 50+ false positives per day without handling
- **Handling:**
  - Exclusion window: Skip 6-9 AM for anomaly scoring (set threshold to infinity)
  - Extract hour from timestamp: `hour = pd.to_datetime(timestamp).hour`
  - Conditional logic: `if hour in [6, 7, 8, 9]: skip_anomaly_detection()`
  - Log suppression: "Morning peak detected at 07:30, suppressed anomaly"
- **Alternative:** Learn hour-based thresholds from data (adaptive)

**EC-3.2.2: Gradual Pressure Drift (No Sudden Anomaly)**
- **Scenario:** Pressure slowly drops over 2 hours (0.05 bar/15-min interval). Z-score < 3 at each point.
- **Is it an anomaly?** Yes (seepage), but traditional Z-score misses it
- **Handling:**
  - Calculate rolling rate: `rate = (pressure_now - pressure_30min_ago) / 30`
  - Flag if rate < -0.05 bar/min for >20 consecutive readings
  - Type: Mark as "seepage" (not "burst")
- **Code:** Combine Z-score AND rate-of-change checks

**EC-3.2.3: Seasonal/Weather Effect Baseline Shift**
- **Scenario:** Winter = higher demand. Summer = lower baseline. EWMA baseline outdated.
- **Expected:** Misaligned thresholds, false positives in off-season
- **Handling:**
  - Season-aware EWMA: Weight recent data more (shorter halflife in summer)
  - Retrain baseline weekly (update `baseline_stats` table)
  - Store hourly baseline templates: baseline_by_hour[7] = different from baseline_by_hour[22]
- **Code:** `ewma_alpha = 0.15` (weight=15% recent, 85% history) — tune per season

**EC-3.2.4: Multiple Simultaneous Anomalies (Zone-Wide Failure)**
- **Scenario:** 5+ sensors trigger anomaly in same zone simultaneously (network-wide pressure drop, not localized leak)
- **Is it a leak?** Probably not (pump failure, valve closure, etc.)
- **Handling:**
  - Check anomaly spread: If >50% of sensors in zone anomalous, flag as "system_event" (not NRW)
  - Suppress individual anomaly alerts
  - Alert: "Zone Z1 pressure drop across all sensors — check pump station / master valve"
- **Code:** `anomaly_count_in_zone = count(anomaly=1, zone=Z1); if anomaly_count_in_zone / sensors_in_zone > 0.5: flag_as_system_event()`

**EC-3.2.5: EWMA Baseline Not Yet Established (Cold Start)**
- **Scenario:** System deployed, no historical data yet, first 10 readings available
- **Problem:** Can't calculate EWMA without baseline
- **Handling:**
  - Use first 10 readings as bootstrap baseline
  - Calculate simple average: `baseline = mean(first_10_readings)`
  - Set std_dev = 0.2 bar (default, conservative estimate)
  - Gradually refine EWMA as data accumulates
  - Mark first 24 hours as "calibration_period" (reduce sensitivity)
- **Code:** `if ewma is None: ewma = mean(last_10_readings); std_dev = 0.2`

---

### 3.3 Classification Edge Cases

**EC-3.3.1: Low Confidence Prediction**
- **Scenario:** Random Forest confidence = 0.52 (barely above 50%), ambiguous signal
- **Handling:**
  - If confidence < 0.65: Mark as "uncertain" instead of definitive burst/seepage
  - Manual review: Queue for human engineer review
  - Use secondary features: If low confidence + expert judgment says "seepage", go with seepage
- **Code:** `if confidence < 0.65: status = 'uncertain'; escalate_to_human_review()`

**EC-3.3.2: New Anomaly Type Not in Training Data**
- **Scenario:** Leak type never seen during training (e.g., "partial pipe collapse" different from burst signature)
- **Problem:** ML predicts one of 3 known types, but it's actually unknown
- **Handling:**
  - Use anomaly score threshold: If no class probability > 0.70, mark as "unknown_type"
  - Recommend: "Type unclear — dispatch expert crew"
  - Collect data: Add to training set, retrain model next month
- **Code:** `if max(class_probabilities) < 0.70: nrw_type = 'unknown'; confidence = 'low'`

**EC-3.3.3: Feature Extraction Missing (Incomplete Data)**
- **Scenario:** Can't calculate `cross_sensor_correlation` because adjacent sensor has no data
- **Problem:** Random Forest expects 8 features, only 7 available
- **Handling:**
  - Use default/median value: `correlation = 0.3` (median historical value)
  - Flag: "Feature approximated due to missing adjacent sensor"
  - Log for debugging
- **Code:** `features = extract_features(anomaly); if null in features: features[null_index] = historical_median(feature)`

**EC-3.3.4: Model Version Mismatch**
- **Scenario:** New model deployed, but old scaler.pkl still used (feature normalization breaks)
- **Handling:**
  - Version check: Store model version in `model_metadata.json`
  - Backend loads: Check version matches feature expectations
  - If mismatch: Use old model until data pipeline updated
  - Alert: Log version mismatch, notify DevOps
- **Code:** `model_version = load('model_metadata.json')['version']; if model_version != scaler_version: raise VersionMismatch()`

---

### 3.4 Localization Edge Cases

**EC-3.4.1: Anomaly at Boundary Between Segments**
- **Scenario:** Pressure wave detected at 23.082°N, 72.683°E — exactly on border of SEG_647 and SEG_648
- **Handling:**
  - Calculate distance to both segments
  - Assign to nearest segment (min distance)
  - Store both nearby segments in `nearby_segments` array
  - Crew can search nearby if first guess wrong
- **Code:** `distances = [distance_to(anomaly_coords, seg.coords) for seg in all_segments]; assigned_segment = segments[argmin(distances)]; nearby = segments[argsort(distances)[:3]]`

**EC-3.4.2: Sensor Correlation Not Available (Isolated Sensor)**
- **Scenario:** Sensor S24 is at zone edge, no adjacent sensors nearby
- **Problem:** Can't use pressure wave correlation for localization
- **Handling:**
  - Fall back to zone-level localization: "Anomaly in Zone Z3"
  - Use sensor's known coordinates as best guess
  - Confidence: 50m segment → zone-level (lower precision)
  - Dispatch message: "Anomaly in Zone Z3 (specific segment unknown — check area around Sensor S24)"
- **Code:** `if not adjacent_sensors_available(): use_zone_level_localization(); confidence = 'low'`

**EC-3.4.3: GIS Data Stale or Incorrect**
- **Scenario:** Pipe segment map outdated, recent construction changed pipe routing
- **Handling:**
  - Timestamp GIS data: Know when last updated
  - If >6 months old: Warn "Segment data may be outdated"
  - Allow manual override: Crew can correct segment on WhatsApp reply
  - Feedback loop: "Actual location was 50m north of SEG_647" → update GIS
- **Code:** `gis_age_days = (now - gis_last_updated).days; if gis_age_days > 180: add_warning('GIS data may be stale')`

**EC-3.4.4: Multiple Segments with Same Coordinates (Overlapping Pipes)**
- **Scenario:** Two parallel pipes (incoming + outgoing) at same location
- **Handling:**
  - Query both segments
  - Return array: `[{segment: SEG_647, pipe: 'feed'}, {segment: SEG_648, pipe: 'return'}]`
  - Dispatch: "Two pipes at this location. Burst could be either."
  - Crew reports back which pipe actually burst
- **Code:** `segments_at_location = query_db("SELECT * FROM segments WHERE lat=?, lng=?"); return_all()`

---

### 3.5 WhatsApp Dispatch Edge Cases

**EC-3.5.1: Crew Phone Number Invalid or Out of Service**
- **Scenario:** Crew's phone number is invalid (missing digits, wrong country code) or phone deactivated
- **Expected Response:** Twilio API error (invalid phone format or delivery failed)
- **Handling:**
  - Validate phone format before sending: `if not is_valid_phone(number): raise InvalidPhoneError()`
  - Twilio error catch: Catch delivery failures, retry once after 30 sec
  - Max retries: 3 times, then mark as "delivery_failed", escalate to supervisor
  - Log: "Failed to reach Crew_B3 at +91-XXXXXXXXXX after 3 attempts"
- **Code:**
  ```python
  try:
      send_whatsapp(crew_phone)
  except TwilioError as e:
      if retry_count < 3:
          retry_after_30_sec()
      else:
          mark_as_failed()
          escalate_to_supervisor()
  ```

**EC-3.5.2: Twilio API Rate Limit Exceeded**
- **Scenario:** 100 anomalies detected simultaneously, all trying to send WhatsApp
- **Expected:** Twilio API rate limit: 100 messages/sec per account (typically)
- **Handling:**
  - Queue messages: Put in Redis queue, process with rate limiting (e.g., 50 msgs/sec)
  - Exponential backoff: If rate limited, wait 1s, then 2s, then 4s before retry
  - Prioritize high-urgency: Burst messages before seepage
- **Code:**
  ```python
  from celery import shared_task
  @shared_task(bind=True, max_retries=3)
  def send_whatsapp_with_retry(self, message_id):
      try:
          send_whatsapp(message_id)
      except TwilioRateLimitError:
          # Exponential backoff
          self.retry(countdown=2 ** self.request.retries)
  ```

**EC-3.5.3: Crew Replies with Ambiguous Message**
- **Scenario:** Crew sends "ok" instead of "DONE", or sends emoji, or message in Hindi
- **Handling:**
  - Fuzzy matching: If message contains "done" / "ok" / "fixed" → accept as resolution
  - Language: Support Gujarati/Hindi keywords ("સમાપ્ત", "तैयार")
  - Emoji support: "✅" → resolved, "❌" → error
  - Unknown response: "Got reply: 'will do soon' — still awaiting completion"
- **Code:**
  ```python
  keywords_resolved = ['done', 'ok', 'fixed', 'resolved', 'completed', '✅', 'સમાપ્ત']
  if any(kw in crew_message.lower() for kw in keywords_resolved):
      mark_as_resolved()
  else:
      log_ambiguous_reply(crew_message)
  ```

**EC-3.5.4: Crew Never Responds to WhatsApp**
- **Scenario:** 6 hours pass, no crew reply, work order stuck in "dispatched" state
- **Handling:**
  - Auto-escalation: After 2 hours, send reminder message
  - After 4 hours: Alert supervisor "Crew B3 not responding"
  - After 6 hours: Reassign to backup crew
  - Fallback: Escalate to senior engineer for phone call
- **Code:**
  ```python
  # Background task runs every 30 min
  @periodic_task
  def check_stale_work_orders():
      stale = WorkOrder.query.filter(
          status='dispatched',
          updated_at < now() - timedelta(hours=2)
      )
      for wo in stale:
          send_reminder_whatsapp(wo)
          if updated_at < now() - timedelta(hours=4):
              escalate_to_supervisor(wo)
  ```

**EC-3.5.5: Duplicate WhatsApp Messages (Idempotency)**
- **Scenario:** Network glitch causes duplicate dispatch request
- **Expected:** Two identical messages sent to crew (confusing)
- **Handling:**
  - Idempotency key: Use anomaly_id + crew_id as key
  - Check before sending: Query DB for existing work order with same anomaly + crew
  - If exists: Return cached result instead of re-sending
- **Code:**
  ```python
  existing = WorkOrder.query.filter_by(
      anomaly_id=anomaly_id,
      assigned_crew_id=crew_id,
      status='sent'
  ).first()
  if existing:
      return existing.message_id  # Don't send again
  ```

---

### 3.6 Authentication & Security Edge Cases

**EC-3.6.1: JWT Token Expired During Long Dashboard Session**
- **Scenario:** Engineer opens dashboard at 9 AM, token valid for 8 hours, uses it at 5 PM — token expired
- **Handling:**
  - Token refresh: Store refresh_token (valid 30 days) alongside access_token (valid 8 hours)
  - Axios interceptor: On 401 response, auto-refresh token
  - If refresh fails: Redirect to login page
  - User doesn't notice interruption
- **Code:**
  ```python
  # Backend: Issue both tokens
  access_token = create_jwt(user_id, expires_in=8h)
  refresh_token = create_jwt(user_id, expires_in=30d, type='refresh')
  
  # Frontend: Axios interceptor
  if response.status === 401:
      refresh_token()  // Auto-refresh
      retry_original_request()
  ```

**EC-3.6.2: Crew Shares WhatsApp Phone Number or Credentials**
- **Scenario:** Crew sells credentials or shares phone, unauthorized person dispatches fake work orders
- **Handling:**
  - Phone verification: WhatsApp messages come from specific verified number only
  - Session limit: Only 1 active session per crew phone at a time
  - Audit log: All actions logged with timestamp + user ID
  - Anomaly detection: If crew dispatching 50 work orders in 1 minute (vs normal 5/day), flag and freeze account
- **Code:**
  ```python
  from audit_log import log_action
  log_action(user_id, action='dispatch', details={anomaly_id, crew_id})
  
  # Check unusual activity
  dispatch_count_today = count_actions(user_id, 'dispatch', since='today')
  if dispatch_count_today > 100:  # Abnormal
      freeze_account(user_id)
      alert_admin()
  ```

**EC-3.6.3: SQL Injection in Search/Filter (History Page)**
- **Scenario:** User enters `zone'; DROP TABLE anomalies; --` in filter box
- **Handling:**
  - Parameterized queries: Never concatenate SQL strings
  - Use ORM (SQLAlchemy): All queries use `.filter()` not raw SQL
  - Input validation: zone must be one of ['Z1', 'Z2', 'Z3']
- **Code:**
  ```python
  # WRONG (vulnerable):
  query = f"SELECT * FROM anomalies WHERE zone = '{zone}'"
  
  # RIGHT (safe):
  query = Anomaly.query.filter_by(zone=zone)
  assert zone in ['Z1', 'Z2', 'Z3']  # Whitelist
  ```

**EC-3.6.4: Crew Accessing Another Zone's Work Orders**
- **Scenario:** Crew B2 (assigned to Z2) tries to fetch work orders for Z1
- **Handling:**
  - Role-based access control: Crew can only see assigned zone
  - API check: `if crew.zone != work_order.anomaly.zone: raise Forbidden()`
  - Frontend: Don't show map data outside assigned zone
- **Code:**
  ```python
  @app.get("/api/work-orders")
  def get_work_orders(current_user: User):
      if current_user.role == 'crew':
          return WorkOrder.query.filter_by(zone=current_user.zone)
      return WorkOrder.query.all()  # Admin sees all
  ```

---

### 3.7 Volume Calculation Edge Cases

**EC-3.7.1: Pressure Drops to Unrealistic Levels**
- **Scenario:** Pressure = 0.2 bar (pipe rupture and severe leakage)
- **Formula:** loss = base_loss × (current_pressure / expected_pressure)
- **Problem:** Ratio = 0.2 / 3.5 = 0.057 → loss ≈ 230 L/day (severe underestimate)
- **Handling:**
  - Cap minimum pressure at 1.0 bar (e.g., formula uses max(current, 1.0))
  - Add severity multiplier: If pressure < 1.0, multiply by 2-3x
  - Output: "Estimated >10,000 L/day (severe rupture)"
- **Code:**
  ```python
  ratio = max(current_pressure, 1.0) / expected_pressure
  loss = base_loss * ratio
  if current_pressure < 1.0:
      loss *= 2.5  # Severity multiplier
  ```

**EC-3.7.2: Expected Pressure Not Available (Missing Field)**
- **Scenario:** Sensor data missing `expected_pressure_bar` column
- **Handling:**
  - Use zone-level average: Lookup historical average for zone at this hour
  - Fallback: Use 3.5 bar (global default for utilities in Gujarat)
  - Log: "Expected pressure unknown for S45, using zone default"
- **Code:**
  ```python
  if expected_pressure is None:
      expected_pressure = get_zone_average(zone, hour)
      if expected_pressure is None:
          expected_pressure = 3.5  # Default
  ```

**EC-3.7.3: Loss Quantification During Off-Peak (Lower Baseline)**
- **Scenario:** Midnight (off-peak), demand low, pressure naturally low (2.8 bar vs normal 3.5 bar)
- **Problem:** During off-peak, any leak appears "smaller" in volume terms
- **Handling:**
  - Normalize by time-of-day: Use 24-hour average as reference, not current expected pressure
  - Flag: "Note: Off-peak leakage may appear lower. Actual impact is [X] L/day if sustained 24h"
- **Code:**
  ```python
  avg_daily_pressure = get_zone_average_daily(zone)
  normalized_loss = base_loss * (current_pressure / avg_daily_pressure)
  actual_24h_loss = normalized_loss  # Annualized estimate
  ```

---

### 3.8 Real-Time Processing Edge Cases

**EC-3.8.1: Sensor Reading Arrives Out-of-Order**
- **Scenario:** Reading for 08:15 AM arrives after 08:20 AM reading (network delay)
- **Handling:**
  - Sort by timestamp before processing: `df.sort_values('timestamp')`
  - Use timestamp, not arrival time, for EWMA baseline
  - Delayed readings still processed, but marked as `processing_delay=True`
- **Code:**
  ```python
  readings = fetch_from_queue()
  readings.sort_by('timestamp')  # Not arrival time
  process(readings)
  ```

**EC-3.8.2: High-Frequency Sensor Data (Sub-5-Min Intervals)**
- **Scenario:** New sensor hardware supports 1-min intervals (instead of 5-min)
- **Problem:** Baseline calculation expects 5-min intervals
- **Handling:**
  - Downsample: Aggregate to 5-min intervals (take mean pressure per 5-min bucket)
  - Or adapt: Recalibrate EWMA window size
  - Support both: Auto-detect interval from timestamp delta
- **Code:**
  ```python
  interval = (timestamps[1] - timestamps[0]).total_seconds()
  if interval < 300:  # <5 min
      downsample_to_5min()
  ```

**EC-3.8.3: System Overload (1000s of Readings/Sec)**
- **Scenario:** Stress test or real large deployment, 1000 sensors sending data
- **Expected:** API can't process, requests queue up
- **Handling:**
  - Celery + Redis queue: Async processing, don't block API
  - Rate limiting: 1000 readings → distribute to 10 background workers
  - Metrics: Monitor queue depth, alert if queue > 10,000 items
  - Graceful degradation: Queue anomalies in priority order (burst → seepage → illegal)
- **Code:**
  ```python
  @app.post("/api/readings/upload")
  async def upload_readings(file):
      readings = parse_csv(file)
      for reading in readings:
          process_reading.apply_async(
              args=[reading],
              priority=1 if severity_high else 0
          )
      return {"status": "queued", "count": len(readings)}
  ```

**EC-3.8.4: Database Connection Pool Exhausted**
- **Scenario:** 50 concurrent users + 10 background workers = 60 DB connections needed, pool size only 30
- **Handling:**
  - Connection pooling: Use SQLAlchemy with pool_size=50, max_overflow=10
  - Monitor pool: Alert if >80% in use
  - Timeout: Set connection timeout to 30s, retry failed connections
- **Code:**
  ```python
  engine = create_engine(
      DATABASE_URL,
      pool_size=50,
      max_overflow=10,
      pool_pre_ping=True  # Check connection alive before reuse
  )
  ```

---

## PART 4: API ENDPOINTS & SPECIFICATIONS

### 4.1 Authentication Endpoints

#### **POST /api/auth/login**
```
Request:
{
  "username": "engineer_001",
  "password": "secure_password"
}

Response (Success 200):
{
  "access_token": "eyJhbGc...",
  "refresh_token": "eyJhbGc...",
  "user": {
    "id": 1,
    "username": "engineer_001",
    "role": "engineer",
    "zone": "Z1"
  },
  "expires_in": 28800
}

Response (Failure 401):
{
  "detail": "Invalid username or password"
}

Edge Cases Handled:
- Account doesn't exist → 401 "Invalid credentials"
- Password incorrect → 401 "Invalid credentials" (don't reveal which)
- Account disabled → 401 "Account inactive"
- Too many failed attempts (5 in 5 min) → 429 "Too many login attempts, try after 15 min"
```

#### **POST /api/auth/refresh-token**
```
Request:
{
  "refresh_token": "eyJhbGc..."
}

Response (Success 200):
{
  "access_token": "new_jwt_token",
  "expires_in": 28800
}

Response (Failure 401):
{
  "detail": "Refresh token invalid or expired"
}

Edge Cases Handled:
- Refresh token expired → 401 "Please login again"
- Refresh token tampered → 401 "Invalid token"
- User deleted since token issued → 401 "User no longer exists"
```

#### **POST /api/auth/logout**
```
Request (Header):
Authorization: Bearer {access_token}

Response (Success 200):
{
  "message": "Logged out successfully"
}

Edge Cases Handled:
- Token already invalidated → Still return 200 (idempotent)
- Token malformed → 401 "Invalid token"
```

---

### 4.2 Anomaly Detection Endpoints

#### **POST /api/anomalies/upload**
```
Request (Multipart Form):
- file: pressure_data.csv (max 100MB)
- metadata: {"zone": "Z1", "description": "Jan 1-3 data"}

CSV Schema Expected:
timestamp,zone,sensor_id,pressure_bar,flow_lpm,expected_pressure_bar,latitude,longitude,segment_id,demand_peak_flag,anomaly_flag,nrw_type,estimated_loss_liters

Response (Accepted 202):
{
  "job_id": "uuid-12345",
  "status": "processing",
  "message": "File queued for processing. Estimate: 30 seconds",
  "data_points": 7200
}

Response (Failure 400):
{
  "detail": "CSV validation failed",
  "errors": [
    "Missing column: pressure_bar",
    "Row 45: Invalid pressure value (-5 bar)"
  ]
}

Background Processing:
1. Parse & validate CSV
2. Interpolate missing values (forward fill)
3. Calculate EWMA baseline per zone/sensor
4. Detect anomalies (Z-score > 3 OR pressure_drop > 20%)
5. Filter morning peak (6-9 AM)
6. Store to DB
7. Trigger classification model on each anomaly
8. Update status → "completed"

Edge Cases Handled:
- File size >100MB → 413 "File too large"
- CSV columns missing → 400 "Missing required columns"
- Invalid timestamps → 400 "Timestamp parse error at row X"
- Pressure out of range → Logged, skipped
- Duplicate timestamp+sensor → Keep first, log warning
- Empty CSV → 400 "No data rows"
- Concurrent uploads same zone → Queue, process sequentially to avoid baseline conflicts
```

#### **GET /api/anomalies?zone=Z1&status=detected&limit=50&offset=0**
```
Query Params:
- zone: Z1, Z2, Z3 (optional, default: all)
- status: detected, classified, localized, dispatched, resolved (optional)
- nrw_type: burst, seepage, illegal_tap (optional)
- start_date: 2025-01-01 (optional, ISO format)
- end_date: 2025-01-07 (optional)
- limit: 1-100 (default 50)
- offset: pagination (default 0)

Response (Success 200):
{
  "total_count": 347,
  "filtered_count": 23,
  "anomalies": [
    {
      "id": "uuid-001",
      "timestamp": "2025-01-01T08:47:00Z",
      "zone": "Z1",
      "sensor_id": "S45",
      "pressure_value": 2.8,
      "baseline_pressure": 3.5,
      "z_score": -4.67,
      "severity_score": 0.89,
      "pressure_rate_of_change": -0.15,
      "nrw_type": "burst",
      "confidence_score": 0.92,
      "estimated_loss_lpd": 3700,
      "latitude": 23.082,
      "longitude": 72.683,
      "segment_id": "SEG_647",
      "status": "classified",
      "detected_at": "2025-01-01T08:47:05Z",
      "created_at": "2025-01-01T08:47:05Z"
    },
    ... (up to 50 items)
  ],
  "page": 1,
  "total_pages": 7
}

Edge Cases Handled:
- Invalid zone filter → 400 "Invalid zone"
- Invalid date format → 400 "Date must be ISO format"
- Offset > total_count → Return empty list (not error)
- No anomalies match filter → 200 with empty array
- User role "crew" requesting other zone → 403 "Forbidden"
- Database connection timeout → 503 "Service temporarily unavailable"
```

#### **GET /api/anomalies/{anomaly_id}**
```
Response (Success 200):
{
  "id": "uuid-001",
  "timestamp": "2025-01-01T08:47:00Z",
  ... (all anomaly fields)
  "related_anomalies": [  # Same sensor in past 2 hours
    {"id": "uuid-002", "timestamp": "2025-01-01T08:30:00Z", "z_score": -2.1}
  ],
  "work_orders": [  # Linked work orders
    {
      "id": "uuid-wo-001",
      "assigned_crew_id": 5,
      "crew_name": "Crew_B3",
      "status": "dispatched",
      "dispatched_at": "2025-01-01T08:50:00Z",
      "message_id": "SM1234567890abcdef"
    }
  ]
}

Response (Failure 404):
{
  "detail": "Anomaly not found"
}

Edge Cases Handled:
- Anomaly ID invalid (not UUID format) → 400 "Invalid anomaly ID"
- Anomaly deleted → 404
- User permission (crew seeing other zone) → 403 "Forbidden"
```

---

### 4.3 Dispatch & Work Order Endpoints

#### **POST /api/anomalies/{anomaly_id}/dispatch**
```
Request Body:
{
  "crew_id": 7,
  "priority": "HIGH"  // Optional, defaults to severity-based
}

Response (Success 202):
{
  "work_order_id": "uuid-wo-001",
  "status": "queued",
  "message": "Dispatching to Crew_B3...",
  "estimated_send_time_sec": 2
}

Then after 2-5 sec, updates to:
{
  "work_order_id": "uuid-wo-001",
  "status": "sent",
  "message_id": "SM1234567890abcdef",
  "sent_at": "2025-01-01T08:50:05Z",
  "crew_phone": "+91-**-****88",  // Masked for security
  "whatsapp_preview": "🚨 BURST DETECTED | Zone Z1 | Est. Loss: 3,700 L/day | GPS: 23.082, 72.683 | Reply DONE when fixed"
}

Response (Failure 400):
{
  "detail": "Crew has active work order in progress"
}

Response (Failure 409):
{
  "detail": "This anomaly already dispatched to Crew_B3"
}

Background Tasks:
1. Verify crew exists & available
2. Fetch anomaly details
3. Generate WhatsApp message
4. Send via Twilio API
5. Store work_order record
6. Update anomaly status → "dispatched"
7. Trigger WebSocket broadcast to frontend (real-time update)

Edge Cases Handled:
- Crew already has 3 active work orders → 400 "Crew at capacity"
- Crew phone number invalid → 400 "Crew phone number invalid"
- Twilio API error → Retry 3 times, then 500 "Failed to send WhatsApp"
- Anomaly already resolved → 409 "Anomaly already resolved"
- Duplicate dispatch request (same anomaly + crew) → Idempotency: return existing work_order_id
- Crew is inactive/deleted → 400 "Crew not available"
- Anomaly too old (>24 hours) → 400 "Anomaly too old to dispatch"
```

#### **GET /api/work-orders?status=dispatched&crew_id=7&limit=20**
```
Query Params:
- status: pending, sent, acknowledged, resolved, failed
- crew_id: integer (optional)
- zone: Z1, Z2, Z3 (optional)
- start_date, end_date: ISO format

Response (Success 200):
{
  "total_count": 156,
  "work_orders": [
    {
      "id": "uuid-wo-001",
      "anomaly_id": "uuid-anom-001",
      "anomaly_type": "burst",
      "zone": "Z1",
      "segment_id": "SEG_647",
      "latitude": 23.082,
      "longitude": 72.683,
      "assigned_crew_id": 7,
      "crew_name": "Crew_B3",
      "crew_phone": "+91-**-****88",
      "dispatched_at": "2025-01-01T08:50:05Z",
      "status": "sent",
      "message_id": "SM1234567890abcdef",
      "acknowledged_at": null,
      "resolved_at": null,
      "crew_response": null,
      "repair_time_minutes": null,
      "estimated_loss_lpd": 3700,
      "created_at": "2025-01-01T08:50:05Z"
    }
  ]
}

Edge Cases Handled:
- Crew_id not found → Return empty list (not error)
- Permission check: Crew can only see own work orders → Filter
- Admin can see all work orders → No filter
```

#### **POST /api/work-orders/{work_order_id}/acknowledge**
```
Request:
{
  "status_update": "En route, ETA 10 min"  // Optional, free-form crew note
}

Response (Success 200):
{
  "work_order_id": "uuid-wo-001",
  "status": "acknowledged",
  "acknowledged_at": "2025-01-01T08:52:30Z"
}

Backend Logic:
- Mark work_order status = "acknowledged"
- Send confirmation to dispatcher dashboard
- Update anomaly status = "acknowledged"

Edge Cases Handled:
- Work order already resolved → 409 "Work order already resolved"
- Crew doesn't own this work order → 403 "Forbidden"
- Work order not found → 404
```

---

### 4.4 Webhook Endpoints (Twilio Callbacks)

#### **POST /webhooks/whatsapp-reply**
```
Received from Twilio (inbound WhatsApp message from crew):

Request Body (Twilio format):
{
  "MessageSid": "SM1234567890abcdef",
  "From": "+91-9876543210",
  "Body": "DONE",
  "Timestamp": "1609459200"
}

Backend Processing:
1. Validate Twilio signature (security)
2. Find work order by MessageSid
3. Check body for resolution keywords ("done", "ok", "fixed", "✅", etc.)
4. Update work_order.resolved_at = now()
5. Calculate repair_time_minutes = resolved_at - dispatched_at
6. Update anomaly status = "resolved"
7. Broadcast WebSocket event to dashboard (auto-refresh)
8. Store crew_response = "DONE"
9. Return 200 OK to Twilio

Response (Success 200):
{
  "status": "received"
}

Response (Failure 403):
{
  "status": "invalid_signature"
}

Edge Cases Handled:
- Message signature invalid (security concern) → Log, ignore, return 403
- Crew message doesn't contain keyword → Store as "partial_response", don't close work order
- Work order not found (orphaned message) → Log, return 200 (don't fail)
- Crew replies with error ("Couldn't find location") → Mark as "escalated", alert supervisor
- Duplicate message (same MessageSid) → Idempotent, don't update twice
- Message older than 5 min → Ignore (assume spam)
```

---

### 4.5 Dashboard KPI Endpoints

#### **GET /api/dashboard/summary?zone=Z1&start_date=2025-01-01&end_date=2025-01-07**
```
Response (Success 200):
{
  "period": "2025-01-01 to 2025-01-07",
  "summary": {
    "total_anomalies": 347,
    "detected_today": 23,
    "resolved_today": 18,
    "resolution_rate": "78.3%",
    "avg_response_time_min": 22,
    "total_loss_prevented_liters": 450000,
    "total_loss_prevented_currency": "₹2250"  // At ₹5 per liter
  },
  "by_type": {
    "burst": {
      "count": 156,
      "resolved": 140,
      "avg_response_min": 18,
      "total_loss_lpd": 3700
    },
    "seepage": {
      "count": 140,
      "resolved": 130,
      "avg_response_min": 25,
      "total_loss_lpd": 1500
    },
    "illegal_tap": {
      "count": 51,
      "resolved": 48,
      "avg_response_min": 30,
      "total_loss_lpd": 800
    }
  },
  "by_zone": {
    "Z1": {"count": 120, "resolved": 110, "loss_lpd": 3500},
    "Z2": {"count": 130, "resolved": 115, "loss_lpd": 2800},
    "Z3": {"count": 97, "resolved": 85, "loss_lpd": 2900}
  },
  "hourly_trend": [
    {"hour": "0-1", "anomalies": 5},
    {"hour": "1-2", "anomalies": 3},
    ...
    {"hour": "23-24", "anomalies": 8}
  ],
  "top_leaky_segments": [
    {"segment_id": "SEG_647", "anomalies": 12, "loss_lpd": 8500},
    {"segment_id": "SEG_512", "anomalies": 8, "loss_lpd": 5200}
  ]
}

Edge Cases Handled:
- No data for date range → Return 200 with all values 0
- Zone doesn't exist → 400 "Invalid zone"
- Date range > 1 year → Warn "Large date range, query may be slow"
- Cache results: Heavy query, cache for 5 minutes
```

---

### 4.6 History & Export Endpoints

#### **GET /api/history/anomalies?limit=100&offset=0**
```
Same filters as GET /api/anomalies, but:
- Always returns resolved + dispatched anomalies (not pending)
- Order by created_at DESC (newest first)
- Include repair_time_minutes in response
- Include crew name who fixed it
```

#### **POST /api/export/csv**
```
Request Body:
{
  "filters": {
    "zone": "Z1",
    "nrw_type": "burst",
    "start_date": "2025-01-01",
    "end_date": "2025-01-31",
    "status": "resolved"
  }
}

Response (Success 200):
- Content-Type: text/csv
- Content-Disposition: attachment; filename=anomalies_2025-01-01_to_2025-01-31.csv

CSV Schema:
anomaly_id,timestamp,zone,sensor_id,nrw_type,latitude,longitude,segment_id,estimated_loss_lpd,crew_name,dispatched_at,resolved_at,repair_time_minutes,created_at

Background:
1. Query DB with filters
2. Limit to max 100,000 rows (prevent memory overload)
3. Stream CSV response (don't load all in memory)
4. Log export action (audit trail)

Edge Cases Handled:
- Query result >100,000 rows → 400 "Result too large, refine filters"
- Invalid date format → 400
- User role "crew" exporting all zones → 403 "Forbidden"
- CSV generation timeout → 504 "CSV generation took too long"
```

---

## PART 5: DATABASE TRANSACTION & CONSISTENCY

### 5.1 Race Conditions

**RC-5.1.1: Double Dispatch**
- **Scenario:** Two engineers simultaneously click "Dispatch" on same anomaly
- **Problem:** Two work orders created, two WhatsApps sent to crew
- **Solution:** Database-level unique constraint + application-level idempotency check

```sql
-- Prevent duplicate dispatches
ALTER TABLE work_orders ADD CONSTRAINT uk_anomaly_crew_undispatch
UNIQUE (anomaly_id, assigned_crew_id) WHERE status != 'failed';

-- Application-level check before sending:
existing_wo = db.query(WorkOrder).filter_by(
    anomaly_id=anomaly_id,
    assigned_crew_id=crew_id
).filter(WorkOrder.status != 'failed').first()

if existing_wo:
    return existing_wo  # Return cached, don't re-dispatch
```

**RC-5.1.2: Concurrent Anomaly Resolution**
- **Scenario:** Crew sends "DONE" reply while engineer manually marks as resolved
- **Problem:** Race condition, both try to update work_order.resolved_at
- **Solution:** Atomic database update, check status before updating

```python
# Use atomic update
result = db.execute(
    update(WorkOrder)
    .where(
        (WorkOrder.id == work_order_id) &
        (WorkOrder.status != 'resolved')
    )
    .values(status='resolved', resolved_at=now())
)

if result.rowcount == 0:
    raise AlreadyResolved("Work order already resolved")
```

---

### 5.2 Data Consistency

**DC-5.2.1: Orphaned Work Orders**
- **Scenario:** Anomaly deleted, but work orders still reference it
- **Solution:** ON DELETE CASCADE

```sql
ALTER TABLE work_orders 
ADD CONSTRAINT fk_anomaly_id 
FOREIGN KEY (anomaly_id) REFERENCES anomalies(id) ON DELETE CASCADE;
```

**DC-5.2.2: Status Transitions**
- **Scenario:** Work order status should follow: pending → sent → acknowledged → resolved
- **Problem:** Can't jump from pending → resolved (missing steps)
- **Solution:** Enforce state machine

```python
VALID_TRANSITIONS = {
    'pending': ['sent', 'failed'],
    'sent': ['acknowledged', 'failed'],
    'acknowledged': ['resolved', 'failed'],
    'resolved': [],
    'failed': ['pending']  # Can retry
}

def update_status(work_order, new_status):
    if new_status not in VALID_TRANSITIONS[work_order.status]:
        raise InvalidStateTransition(
            f"Cannot go from {work_order.status} to {new_status}"
        )
    work_order.status = new_status
    db.commit()
```

---

## PART 6: PERFORMANCE & SCALABILITY

### 6.1 Database Indexing

```sql
-- Frequently queried columns
CREATE INDEX idx_anomaly_timestamp ON anomalies(timestamp DESC);
CREATE INDEX idx_anomaly_zone_status ON anomalies(zone, status);
CREATE INDEX idx_work_order_crew_status ON work_orders(assigned_crew_id, status);
CREATE INDEX idx_anomaly_detected_at ON anomalies(detected_at DESC);

-- Composite index for common filter combo
CREATE INDEX idx_anomaly_zone_type_resolved 
ON anomalies(zone, nrw_type, status) 
WHERE status = 'resolved';
```

### 6.2 Query Optimization

```python
# WRONG (N+1 query problem):
anomalies = db.query(Anomaly).all()
for anomaly in anomalies:
    crew_name = db.query(WorkOrder).filter_by(anomaly_id=anomaly.id).crew.name
    # Runs 1 + N queries

# RIGHT (Join eagerly):
anomalies = db.query(Anomaly).outerjoin(WorkOrder).options(
    joinedload(Anomaly.work_orders).joinedload(WorkOrder.assigned_crew)
).all()
# Runs 1 query with joins
```

### 6.3 Caching Strategy

```python
from functools import lru_cache
from redis import Redis

redis = Redis(host='localhost', port=6379, db=0)

# Cache dashboard summary for 5 minutes
@app.get("/api/dashboard/summary")
def dashboard_summary():
    cache_key = "dashboard_summary:Z1:2025-01-01_2025-01-07"
    cached = redis.get(cache_key)
    if cached:
        return json.loads(cached)
    
    result = compute_summary()  # Expensive query
    redis.setex(cache_key, 300, json.dumps(result))  # 5 min TTL
    return result

# Invalidate cache when new anomaly resolved
@app.post("/webhooks/whatsapp-reply")
def handle_reply():
    # ... update work order ...
    redis.delete("dashboard_summary:*")  # Clear all dashboard caches
```

---

## PART 7: PRODUCTION DEPLOYMENT CHECKLIST

### 7.1 Before Go-Live

```
✓ Database backups configured (daily automated backups to S3)
✓ Environment variables in .env (not hardcoded)
✓ API rate limiting enabled (100 requests/min per user)
✓ HTTPS only (no HTTP)
✓ JWT secret rotated
✓ CORS whitelist set (only frontend domain)
✓ Twilio credentials verified
✓ WhatsApp phone numbers verified in Twilio
✓ Database migrations tested (can rollback)
✓ Load testing passed (1000 concurrent users)
✓ Error logging configured (Sentry or equivalent)
✓ APM monitoring setup (New Relic or equivalent)
✓ Health check endpoints working
✓ Graceful shutdown implemented
```

### 7.2 Monitoring & Alerting

```python
# Health check endpoint
@app.get("/api/health")
def health_check():
    db_ok = check_db_connection()
    redis_ok = check_redis_connection()
    twilio_ok = check_twilio_credentials()
    
    status = "healthy" if all([db_ok, redis_ok, twilio_ok]) else "degraded"
    
    return {
        "status": status,
        "database": "ok" if db_ok else "error",
        "cache": "ok" if redis_ok else "error",
        "twilio": "ok" if twilio_ok else "error",
        "timestamp": datetime.now().isoformat()
    }

# Alert if any service down
setup_monitoring_alert(
    endpoint="/api/health",
    check_field="status",
    expected="healthy",
    alert_if_down_for_secs=60
)
```

---

## PART 8: FINAL IMPLEMENTATION REQUIREMENTS

Generate **production-ready code** that includes:

1. **Backend (FastAPI):** All endpoints, ML integration, database ORM, error handling, logging
2. **Frontend (React):** Dashboard, dispatch console, history, real-time updates via WebSocket
3. **ML Module:** Anomaly detector, classifier, feature extraction, model serving
4. **Database:** Schema, migrations, indices, constraints
5. **Deployment:** Docker, docker-compose, CI/CD pipeline
6. **Tests:** Unit tests (>80% coverage), integration tests, load tests
7. **Documentation:** API docs (auto-generated), deployment guide, troubleshooting

**All code must handle the edge cases documented above. No shortcuts. No mocks in production code.**

---

## EXECUTION INSTRUCTION FOR CLAUDE

Generate the complete, production-ready codebase. Include:
- Every file mentioned in SECTION 4 (Folder Structure)
- All endpoints with full error handling
- Database migrations
- ML model serving
- Real-time WebSocket integration
- Docker deployment configuration
- Comprehensive logging and monitoring
- All edge cases handled as specified in PART 3

Start with backend (main.py + routes), then database models, then ML services, then frontend components. Each file should be complete and deployable.
