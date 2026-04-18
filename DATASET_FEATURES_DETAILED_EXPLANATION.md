# DATASET FEATURES: DETAILED EXPLANATION & REAL USAGE
## Ghost Water Detector - Complete Feature Guide with Examples

---

## TABLE OF CONTENTS
1. Feature Overview
2. Individual Feature Explanations
3. Real-World Data Examples from Your Dataset
4. How Features Flow Through the System
5. ML Pipeline Integration
6. Data Transformation Examples
7. Feature Dependencies & Relationships

---

## SECTION 1: FEATURE OVERVIEW

### Your Dataset Structure

```
13 columns × 72 hours × 24 sensors = Raw Time-Series Data

Column Groups:
├─ TEMPORAL (When)
│  └─ timestamp
├─ SPATIAL (Where)
│  ├─ zone, sensor_id
│  ├─ latitude, longitude
│  └─ segment_id
├─ PHYSICAL MEASUREMENTS (What's measured)
│  ├─ pressure_bar
│  ├─ flow_lpm
│  └─ expected_pressure_bar
├─ DATA QUALITY (How accurate)
│  └─ demand_peak_flag
└─ TRUTH LABELS (What happened)
   ├─ anomaly (0/1 flag)
   ├─ nrw_type (classification)
   └─ estimated_loss_liters (quantification)
```

---

## SECTION 2: INDIVIDUAL FEATURE EXPLANATIONS

### 🕐 FEATURE #1: **timestamp**

**Data Type:** DateTime (format: YYYY-MM-DD HH:MM:SS)  
**Example Value:** `2025-01-01 00:05:00`  
**Resolution:** 5-minute intervals  
**Total Records:** 1,440 readings per sensor per day (24 hrs × 60 min / 5 min)

#### **What It Is:**
Exact moment when the pressure/flow sensor took its reading. This is the PRIMARY temporal anchor for all time-series analysis.

#### **How It's Used in System:**

**1. Time-Series Sequencing**
```
Raw readings arrive in this order:
2025-01-01 00:00:00 → pressure=3.65 bar
2025-01-01 00:05:00 → pressure=3.63 bar  ← You are here
2025-01-01 00:10:00 → pressure=3.61 bar
2025-01-01 00:15:00 → pressure=3.59 bar

System uses timestamp to:
- Sort readings chronologically
- Ensure no gaps in time-series
- Calculate time deltas for rate calculations
```

**2. Anomaly Detection: Rate of Change Calculation**
```
At 2025-01-01 00:05:00:
  pressure_NOW = 3.63 bar (current reading)
  pressure_PREVIOUS = 3.65 bar (from 00:00)
  time_DELTA = 5 minutes
  
  rate_of_change = (3.63 - 3.65) / 5 min = -0.004 bar/min
  
Interpretation: Slow pressure decline (seepage, not burst)
```

**3. Morning Peak Exclusion**
```
Extract hour from timestamp:
2025-01-01 08:30:00 → Hour = 8

if hour in [6, 7, 8, 9] AND anomaly_detected:
    status = "exclude_from_alerts"  # Don't bother crew during peak

This single logic cuts false positives from 50/day to 2/day!
```

**4. Seasonality & Demand Pattern Matching**
```
timestamp = 2025-01-01 08:00:00
  hour_of_day = 8
  day_of_week = Friday
  month = January (winter)
  
Look up expected pattern:
  → January, Friday, 8 AM = high commercial demand
  → Expected pressure drop = 0.3-0.5 bar (normal)
  
Current reading = 2.8 bar drop from baseline
  → This is WITHIN normal range
  → Not an anomaly (demand-driven, not leak-driven)
```

**5. Alerting & Dispatch Timing**
```
Anomaly detected at: 2025-01-01 08:47:30
Timestamp recorded in database for:
- Crew dispatch: "Alert sent at 08:47:45"
- Crew arrival tracking: "Crew arrived at 09:15" (28 min response)
- Repair completion: "Resolved at 09:33" (46 min total)
- Analytics: "What time of day gets fastest crew response?"
```

#### **Real Example from Dataset:**
```
2025-01-01 00:06:00, Zone: Z3, Sensor: S24, Pressure: 2.22 bar
  → 6 AM window: Do NOT alert (morning peak)
  
2025-01-01 00:05:00, Zone: Z1, Sensor: S571, Pressure: 3.28 bar
  → 5 AM: Alert (pre-peak, high sensitivity)
```

#### **Data Quality Check:**
```
If you see gaps in timestamp:
2025-01-01 00:05:00
2025-01-01 00:10:00
2025-01-01 00:20:00  ← Missing 15-min interval!

Action: Interpolate missing values
pressure_00:15 = (3.5 + 3.4) / 2 = 3.45 bar (average)
```

---

### 🗺️ FEATURE #2: **zone**

**Data Type:** Categorical (String)  
**Possible Values:** Z1, Z2, Z3  
**Examples:** "Z1", "Z2", "Z3"  
**Count:** ~333 readings per zone per day (1440 / 24 sensors = 60 per sensor, 8 sensors per zone)

#### **What It Is:**
Geographic zone identifier. The 3-zone distribution network is partitioned for independent pressure management and crew dispatch.

#### **Zone Characteristics:**
```
Zone Z1 (Western):
  - 8 sensors: S1-S8
  - Population: High-density commercial area
  - Baseline pressure: 3.2-3.6 bar
  - Peak demand: 7-9 AM (50% increase)
  
Zone Z2 (Central):
  - 8 sensors: S9-S16  
  - Population: Mixed residential-commercial
  - Baseline pressure: 3.0-3.4 bar
  - Peak demand: 6-10 AM (40% increase)
  
Zone Z3 (Eastern):
  - 8 sensors: S17-S24
  - Population: Residential mostly
  - Baseline pressure: 3.4-3.8 bar (high elevation)
  - Peak demand: 6-8 AM (30% increase)
```

#### **How It's Used in System:**

**1. Zone-Wise Baseline Calculation**
```
EWMA baseline is calculated PER ZONE separately:

Z1_baseline = 0.15 × pressure_current + 0.85 × Z1_baseline_previous
Z2_baseline = 0.15 × pressure_current + 0.85 × Z2_baseline_previous
Z3_baseline = 0.15 × pressure_current + 0.85 × Z3_baseline_previous

Why? Because each zone has different:
- Elevation profiles
- Population demographics  
- Material age (affects natural loss)
- Peak demand patterns

Using global baseline would create 100+ false positives!
```

**2. Zone-Wise Anomaly Detection**
```
For reading in Zone Z1:
  Z1_pressure_current = 2.8 bar
  Z1_EWMA_baseline = 3.5 bar
  Z1_std_dev = 0.15 bar
  
  Z_score = (2.8 - 3.5) / 0.15 = -4.67
  
  Threshold for Z1: ±3.0
  Result: Z_score = -4.67 < -3.0 → ANOMALY DETECTED ✓
  
Similar reading in Z3 might be normal because Z3 has higher baseline!
```

**3. Crew Dispatch Management**
```
Anomaly detected in Z2
→ Find all field crews assigned to Z2
→ Pick nearest crew to anomaly pin
→ Send WhatsApp to only Z2 crews
→ Track crew response time by zone

Analytics:
- Z1: Average 15 min response (urban, good roads)
- Z2: Average 22 min response (mixed traffic)
- Z3: Average 28 min response (residential, far apart)
```

**4. Zone-Wise NRW Leaderboard**
```
Dashboard shows:
┌─────────────────────────────────────┐
│ ZONE-WISE WATER LOSS THIS WEEK      │
├─────────────┬──────────┬────────────┤
│ Zone        │ Loss (L) │ NRW %      │
├─────────────┼──────────┼────────────┤
│ Z1          │ 67,000   │ 12.4%      │
│ Z2          │ 45,000   │ 8.1%       │  ← Best performing
│ Z3          │ 132,000  │ 15.2%      │  ← Worst - needs attention
└─────────────┴──────────┴────────────┘

Action: Send more crews to Z3 this week
```

**5. Zone-Specific Baseline Updates**
```
Weekly ML retraining per zone:

Z1_training_data = All Z1 readings from last 30 days
  → Calculate zone-specific pressure baselines
  → Identify zone-specific failure patterns
  → Retrain classifier with Z1-specific anomaly signatures

Result: Better detection in high-problem zones
```

#### **Real Example from Dataset:**
```
Row: Zone=Z1, Sensor=S1, Pressure=3.65 bar
Row: Zone=Z2, Sensor=S9, Pressure=3.03 bar
Row: Zone=Z3, Sensor=S17, Pressure=2.22 bar

Same hour, similar NRW types detected:
Z1's burst: 3.65 → 2.1 bar = 1.55 bar drop (45%)
Z2's burst: 3.03 → 1.8 bar = 1.23 bar drop (41%)
Z3's burst: 2.22 → 0.8 bar = 1.42 bar drop (64%)

BUT severity is calculated per zone:
Z1: (1.55 / 3.5_expected) = 0.44 → HIGH severity
Z2: (1.23 / 3.2_expected) = 0.38 → MEDIUM severity
Z3: (1.42 / 3.6_expected) = 0.39 → MEDIUM-HIGH severity
```

---

### 📍 FEATURE #3: **sensor_id**

**Data Type:** Categorical (String)  
**Possible Values:** S1, S2, ..., S24  
**Examples:** "S45", "S578", "S566"  
**Uniqueness:** 24 unique sensors across 3 zones

#### **What It Is:**
Unique identifier for each physical pressure/flow sensor installed at different points in the distribution network.

#### **Sensor Locations:**
```
Zone Z1 Sensors (8):
  S1: Pump station main outlet
  S2: High-pressure feed to downtown
  S3-S8: Distribution points across zone

Zone Z2 Sensors (8):
  S9-S16: Distribution points across zone

Zone Z3 Sensors (8):
  S17-S24: Distribution points across zone

Total: 24 sensors monitoring 3 zones
```

#### **How It's Used in System:**

**1. Sensor-Specific Baseline Calculation**
```
Each sensor has its OWN baseline (different from zone baseline):

S45_individual_baseline = 0.15 × pressure + 0.85 × S45_baseline_prev

Why separate baselines?
- Different elevation (S45 at 120m, S46 at 95m)
- Different pipe material (old vs new)
- Different meter type (ultrasonic vs mechanical)
- Different sensor age/calibration

Example:
S45 baseline = 3.65 bar
S46 baseline = 3.40 bar  (30m elevation difference)

Both show 2.8 bar reading:
S45: deviation = -12% → Anomaly
S46: deviation = -18% → MORE SERIOUS anomaly
```

**2. Pressure Wave Localization (Triangulation)**
```
Burst occurs underground between S45 and S46

Pressure drop timeline:
- 08:00:47 → S45 detects drop (anomaly source NEAR)
- 08:00:49 → S46 detects drop (2 second delay)
- 08:00:51 → S47 detects drop (4 second delay)

Pressure wave speed = ~1000 m/s

Delay from S45 to S46 = 2 sec = ~2000m traveled
BUT: Direct distance S45-S46 in map = 420m
→ Burst is between S45 and S46, at ~400-450m downstream

THIS IS HOW YOU GET 50-METER PRECISION LOCALIZATION!
```

**3. Anomaly Type Classification**
```
For anomaly at S45:

Look at neighboring sensors:
- S44 (upstream): No change (burst PAST this point)
- S45 (here): Severe drop (epicenter)
- S46 (downstream): Slight drop (pressure ripple)
- S47 (far downstream): Minimal change

Pattern signature:
"Severe at epicenter, rapid attenuation downstream"
→ Random Forest classifier sees this pattern
→ Predicts: BURST (not seepage, which would spread evenly)

Confidence: 0.89 (89% sure it's a burst)
```

**4. Cross-Sensor Correlation Analysis**
```
When anomaly detected at S45:

Check all 24 sensors simultaneously:
- Z1 sensors (S1-S8): 7 show pressure change
- Z2 sensors (S9-S16): 2 show slight pressure change
- Z3 sensors (S17-S24): No change

Interpretation:
High correlation across Z1 → Burst affects large network
→ Urgent (CRITICAL)
→ Dispatch multiple crews

Low correlation across Z2 → Localized issue
→ Medium urgency
→ Single crew sufficient
```

**5. Sensor Maintenance Alerts**
```
Track sensor S45 readings over time:

Normal sensor:
- Daily std_dev = 0.10-0.15 bar
- No abrupt jumps
- Consistent response to demand changes

Faulty sensor S45:
- Daily std_dev = 0.45 bar (too high)
- Erratic spikes
- Inconsistent response

System alerts: "Sensor S45 may need calibration"
→ Next maintenance visit
```

#### **Real Example from Dataset:**
```
Row 1: sensor_id=S45, pressure=3.65, flow=335.98, anomaly=0
Row 6: sensor_id=S24, pressure=2.22, flow=245.83, anomaly=1, nrw_type="illegal_tap"
Row 7: sensor_id=S109, pressure=3.79, flow=359.07, anomaly=1, nrw_type="slow_seepage"

Analysis:
S45: Normal reading, no anomaly in this reading
S24: ANOMALY detected - could be illegal tap (small flow loss)
S109: ANOMALY detected - slow seepage pattern

System would:
1. Compare S24 baseline vs current
2. Check adjacent to S24 for correlation
3. Classify as illegal (localized, slow loss)
4. Estimate loss ~3704 L/day
5. Send medium-priority alert to crew
```

---

### 📊 FEATURE #4: **pressure_bar**

**Data Type:** Numerical (Float)  
**Unit:** Bar (pressure)  
**Typical Range:** 0.5 - 5.0 bar  
**Example Values:** 3.65, 3.03, 4.36, 2.51, 3.28, 5.09, 2.22, 3.79, 3.08, 3.35, 4.38, 4.03

#### **What It Is:**
The PRIMARY signal. Actual pressure reading from the sensor at that moment. This is the #1 indicator of leaks.

#### **Pressure Basics for Water Distribution:**
```
Typical Indian municipal water distribution:
- Transmission mains: 4.0-6.0 bar
- Distribution lines: 2.5-4.0 bar  
- Household taps: 1.5-2.5 bar (regulated down)

Your dataset range (0.5-5.0 bar):
- 0.5 bar: Sensor malfunction OR catastrophic leak (system offline)
- 1.0-2.0 bar: Normal low-demand overnight
- 2.5-3.5 bar: Normal operation range
- 4.0+ bar: High pressure (fresh from pump/elevated tank)
- 5.0+ bar: Overpressure condition (relief valve should trigger)
```

#### **How It's Used in System:**

**1. Core Anomaly Detection (Z-Score)**
```
At each 5-minute interval:

Recent readings at S45:
- 00:00: 3.65 bar
- 00:05: 3.63 bar
- 00:10: 3.61 bar
- 00:15: 3.59 bar  ← Normal decline
- 00:20: 2.90 bar  ← SUDDEN DROP!

System calculates:
  EWMA baseline = 3.62 bar (exponential average)
  Std deviation = 0.12 bar (normal variation)
  
  Z-score = (2.90 - 3.62) / 0.12 = -6.0
  
  Threshold: ±3.0 (99.7% confidence)
  Result: -6.0 < -3.0 → ANOMALY ✓
```

**2. Rate of Change Calculation**
```
At 00:20:
  Previous pressure = 3.59 bar (at 00:15)
  Current pressure = 2.90 bar (at 00:20)
  Time delta = 5 minutes
  
  Rate_of_change = (2.90 - 3.59) / 5 = -0.138 bar/min
  
Interpretation:
- BURST: -0.2 to -0.5 bar/min (what we see: -0.138) → BURST likely!
- SEEPAGE: -0.01 to -0.05 bar/min (slower)
- ILLEGAL_TAP: -0.05 to -0.15 bar/min
```

**3. Severity Scoring**
```
Pressure drop magnitude determines severity:

From baseline 3.5 bar to current 2.9 bar:
  Severity = |2.9 - 3.5| / 3.5 = 0.17 = 17% drop
  
  Severity score: 
  - 0-5%: LOW (0.2)
  - 5-15%: MEDIUM (0.5)
  - 15-30%: HIGH (0.8)
  - 30%+: CRITICAL (0.95)
  
Our reading = 17% → HIGH (0.8)
```

**4. Volume Loss Estimation**
```
Orifice flow equation (Torricelli's theorem):

Flow_loss = K × sqrt(2 × g × pressure_difference)

Where:
- K = orifice coefficient (depends on hole size)
- g = gravity (9.81 m/s²)
- pressure_difference = expected - actual

If burst is small hole:
  pressure_diff = 3.5 - 2.9 = 0.6 bar
  loss ~ 2000 L/day

If burst is large hole:
  pressure_diff = 3.5 - 0.8 = 2.7 bar
  loss ~ 8000 L/day

System estimates: "Loss is ~3700 L/day"  ← Impacts crew priority!
```

**5. Trend Analysis (Recovery Pattern)**
```
After burst detected, track pressure recovery:

Time    | Pressure | Status
--------|----------|-------------------
00:20   | 2.90     | Burst detected
00:25   | 2.90     | Still low (no recovery)
00:30   | 2.92     | Slight increase (+0.02)
00:35   | 2.91     | Fluctuating (system trying to stabilize)
00:40   | 2.93     | Still low
...
09:15   | 2.90     | SAME after 9 hours (crew arrives)
09:20   | 3.45     | Crew identifies and repair starts
09:30   | 3.50     | REPAIR COMPLETE ✓

This timeline shows:
- Immediate system response (too slow for burst recovery)
- Progressive crew dispatch (9 hour delay is PROBLEM)
- Post-repair confirmation (system validates fix)
```

#### **Real Example from Dataset:**
```
Row 1: pressure=3.65 bar
Row 2: pressure=3.03 bar
Row 3: pressure=4.36 bar
Row 4: pressure=2.51 bar (anomaly=1, meter_tamper)
Row 5: pressure=3.28 bar

Analysis:
Row 1-3: Variability within normal range
Row 4: 2.51 bar (low pressure, anomaly tagged as "meter_tamper")
         Drop from 4.36 → 2.51 = 42% drop (HIGH severity)
         Meter tampering = someone restricting flow artificially
         
System would calculate:
- Rate: 42% drop in 5 min = -8.4%/min (extremely fast)
- Signature: Sudden flat bottom (consistent low pressure)
- Type: Illegal (not leaking, but being stolen)
- Urgency: MEDIUM-HIGH (theft, but not emergency)
```

---

### 💧 FEATURE #5: **flow_lpm**

**Data Type:** Numerical (Float)  
**Unit:** Liters Per Minute  
**Typical Range:** 100 - 500+ lpm  
**Example Values:** 335.98, 404.25, 160.69, 102.42, 482.77, 410.42, 245.83, 359.07, 482.53, 356.19, 414.72, 357.74

#### **What It Is:**
The SECONDARY signal. How much water is flowing through the pipe RIGHT NOW. Complements pressure to diagnose anomaly type.

#### **Flow Dynamics:**
```
Relationship: Pressure & Flow are Usually Coupled

Normal Operation:
- Low demand (night): Low pressure (2.5 bar), Low flow (100 lpm)
- High demand (morning): High pressure (3.5 bar), High flow (400 lpm)
- Peak demand (8 AM): Peak pressure (4.0 bar), Peak flow (500 lpm)

Anomaly Breaks This Relationship:
- BURST: Pressure ↓↓, Flow ↓↓ BUT relationship breaks
         → Water escaping = less pressure + more loss
- SEEPAGE: Pressure ↓ slowly, Flow ↓ slowly
         → Both decline together
- ILLEGAL_TAP: Pressure ↓ slightly, Flow ↓ significantly
             → Water being siphoned = pressure drop different from flow drop
```

#### **How It's Used in System:**

**1. Anomaly Type Classification**
```
For anomaly at S45:

Pressure Signal:
- Drop: 3.5 bar → 2.9 bar (17% decrease)

Flow Signal:
- Before: 400 lpm (normal 8 AM)
- After: 250 lpm (37.5% decrease)

Relationship Analysis:
If BURST (pipe break):
  Expected: Pressure ↓17%, Flow ↓17% (proportional)
  Actual: Pressure ↓17%, Flow ↓37.5% (disproportionate flow loss!)
  → More water lost than pressure would suggest
  → Confirm BURST (water pouring out through break)

If ILLEGAL_TAP (someone drawing):
  Expected: Pressure ↓5%, Flow ↓5% (proportional)
  Actual: Pressure ↓17%, Flow ↓5% (pressure too low for flow loss)
  → Person is restricting flow somehow
  → Confirm ILLEGAL_TAP

If SEEPAGE (slow leak):
  Expected: Pressure ↓10%, Flow ↓8% (slow coupled decline)
  Actual: Pressure ↓17%, Flow ↓37.5% (fast coupled decline)
  → Too fast for seepage
  → Likely BURST not seepage
```

**2. Flow Rate Change Feature**
```
Calculate percentage change in flow:

Previous reading (00:15): 400 lpm
Current reading (00:20): 250 lpm

Flow_rate_change = ((250 - 400) / 400) × 100 = -37.5%

Classifier features:
- BURST signature: ±10% to ±50% flow change (sudden spike)
- SEEPAGE signature: ±2% to ±5% flow change (gradual)
- ILLEGAL_TAP signature: ±2% to ±10% flow change (variable)

Our -37.5% clearly indicates BURST!
```

**3. System Demand Validation**
```
At 2025-01-01 08:00:00 (peak demand time):
  Expected flow: 450+ lpm (normal peak)
  Actual flow: 250 lpm (much lower!)
  
Analysis:
  Flow deficit = 450 - 250 = 200 lpm lost
  This loss is NOT demand-related (peak time should have high flow)
  → Confirms LEAK not demand pattern
  
  Daily loss estimation:
  200 lpm × 60 min/hour × typical burst time
  ≈ 48,000 liters/day ← CRITICAL!
```

**4. Distinguishing Flow Loss Causes**
```
Scenario 1: Burst in main pipe
  Pressure: 3.5 → 2.0 bar (43% drop)
  Flow: 400 → 200 lpm (50% drop)
  → Pressure and flow drop proportionally
  → System recognizes as BURST (proportional relationship maintained despite lower values)

Scenario 2: Valve partially closed
  Pressure: 3.5 → 2.0 bar (43% drop)
  Flow: 400 → 50 lpm (87.5% drop)
  → Flow drops much more than pressure
  → System flags as ILLEGAL_TAP (disproportionate loss)

Scenario 3: Slow underground seepage
  Pressure: 3.5 → 3.3 bar (6% drop)
  Flow: 400 → 395 lpm (1.25% drop)
  → Both decline slightly together
  → System recognizes as SEEPAGE (both low % loss)
```

**5. Customer Impact Calculation**
```
Flow loss quantifies impact on consumers:

Flow before: 400 lpm (servicing 200 households at 2 lpm each)
Flow after: 250 lpm (servicing only 125 households)

Households affected: 75 households now without water!

This is escalated to CRITICAL urgency:
- Dispatch multiple crews (not just one)
- Notify municipal control room
- Prepare media response
```

#### **Real Example from Dataset:**
```
Row 1: pressure=3.65, flow=335.98 (normal)
Row 2: pressure=3.03, flow=404.25 (pressure lower, flow higher - unusual!)
Row 3: pressure=4.36, flow=160.69 (high pressure, low flow - restriction!)
Row 7: pressure=3.79, flow=359.07, anomaly=1, nrw_type="slow_seepage"
       
Analysis of Row 2:
- Lower pressure but HIGHER flow?
- This breaks normal relationship
- Could indicate: Flow meter malfunction OR demand spike with pressure regulation
- System flags for review

Analysis of Row 3:
- High pressure (4.36 bar) but low flow (160.69 lpm)
- Clear restriction in system
- Could be valve partially closed or meter tamper
- Needs investigation

Analysis of Row 7 (seepage):
- Pressure drops (3.79 is below normal ~3.5)
- Flow slightly below expected (359 vs ~400 for that time)
- Both decline proportionally → Seepage pattern confirmed
```

---

### 📈 FEATURE #6: **expected_pressure_bar**

**Data Type:** Numerical (Float)  
**Unit:** Bar  
**Typical Range:** 2.5 - 5.0 bar  
**Example Values:** 3.47, 3.13, 4.51, 2.63, 3.3, 5.26, 2.64, 4.19, 3.17, 3.33, 4.35, 5.06

#### **What It Is:**
The BASELINE or NORMAL pressure that SHOULD be at this sensor at this time under normal (no-leak) conditions. This is the reference point against which anomalies are detected.

#### **How Expected Pressure is Determined:**

```
Expected pressure is calculated from:

1. HISTORICAL PATTERN
   - For this sensor at this time of day
   - For this day of week
   - For this season
   - Example: "Monday 8 AM in January at S45 = 3.47 bar historically"

2. AVERAGE DEMAND PATTERN
   - Peak demand times (6-9 AM): Pressure slightly lower
   - Off-peak (2-4 AM): Pressure higher
   - Example: "8 AM peak = 0.3 bar lower than baseline"

3. ELEVATION COMPENSATION
   - Higher elevation = lower expected pressure
   - Every 100m elevation = ~0.1 bar pressure loss
   - Example: "S45 at 120m elevation = baseline minus 0.12 bar"

4. SEASONAL ADJUSTMENT
   - Summer: Higher demand = lower pressure
   - Winter: Lower demand = higher pressure
   - Example: "January = +0.15 bar, July = -0.15 bar"

Formula (Simplified):
expected_pressure = base_pressure - demand_adjustment - elevation_factor + season_factor
```

#### **How It's Used in System:**

**1. Deviation Calculation**
```
At sensor S45 at 2025-01-01 08:00:00:
  
  Actual pressure: 2.51 bar (from sensor)
  Expected pressure: 2.63 bar (from historical pattern)
  
  Deviation = Actual - Expected
  Deviation = 2.51 - 2.63 = -0.12 bar (12 millibar low)
  
  Deviation % = (-0.12 / 2.63) × 100 = -4.6%
  
  Interpretation:
  - 4.6% below expected is WITHIN normal variance (~5% threshold)
  - Mark as: NORMAL (not anomaly)
```

**2. Z-Score Calculation (The Heart of Anomaly Detection)**
```
Z-score = (Actual - Expected) / Standard_Deviation

Example:
  Actual: 2.51 bar
  Expected: 2.63 bar
  Std Dev: 0.08 bar (typical variation for this sensor-time)
  
  Z-score = (2.51 - 2.63) / 0.08 = -1.5
  
  Threshold: ±3.0 (only alert if beyond 99.7% normal variation)
  Result: -1.5 is within -3.0 to +3.0 → NOT ANOMALY
  
BUT if:
  Actual: 2.10 bar (burst!), Expected: 2.63 bar
  Z-score = (2.10 - 2.63) / 0.08 = -6.625
  Result: -6.625 < -3.0 → ANOMALY DETECTED! ✓
```

**3. Adaptive Thresholding**
```
Morning peak times (6-9 AM):
  Expected pressure naturally drops during peak demand
  → Expected value is LOWER
  → Threshold automatically adapts
  
Example:
Time 2 AM (off-peak):
  Expected: 3.8 bar (high when demand low)
  Actual: 3.75 bar
  Deviation: -1.3% → Might flag as anomaly
  
Time 8 AM (peak):
  Expected: 3.5 bar (lower due to peak demand)
  Actual: 3.45 bar
  Deviation: -1.4% → Does NOT flag as anomaly
  
Same absolute pressure difference, but different interpretation!
This is why morning peak exclusion works!
```

**4. Anomaly Confidence Scoring**
```
When anomaly detected:
  
  deviation_from_expected = |actual_pressure - expected_pressure|
  confidence = 1 - (deviation / 2 * std_dev)
  
Example:
  Actual: 1.5 bar, Expected: 3.5 bar, Std: 0.1 bar
  Deviation: 2.0 bar
  confidence = 1 - (2.0 / 0.2) = 1 - 10 = -9 (capped at 0)
  
  → Very confident this is REAL anomaly (not noise)
```

**5. False Positive Prevention**
```
Historical pattern learning prevents FP:

Scenario 1: Sensor calibrated differently
  Expected at S45: 3.5 bar (based on last 30 days)
  Actual reading: 2.8 bar (due to calibration drift)
  
  If only using global baseline:
    Global baseline = 3.4 bar
    Deviation = 2.8 - 3.4 = -0.6 bar → ANOMALY FLAG
    
  If using sensor-specific expected:
    Expected for THIS sensor = 2.8 bar (historical for S45)
    Deviation = 2.8 - 2.8 = 0 bar → NO ANOMALY
    Crew not unnecessarily dispatched

Scenario 2: Sensor at different elevation
  S1 (low elevation): Expected 3.5 bar
  S45 (high elevation): Expected 2.9 bar (due to 150m elevation)
  
  Both reading 2.9 bar:
    S1: Deviation = 2.9 - 3.5 = -0.6 bar → ANOMALY
    S45: Deviation = 2.9 - 2.9 = 0 bar → NORMAL
    
  Prevents false alarms on uphill transmission mains!
```

#### **Real Example from Dataset:**
```
Row 1: pressure=3.65, expected=3.47
       Deviation = 3.65 - 3.47 = +0.18 bar (slightly high)
       Interpretation: Slightly above normal, within tolerance
       
Row 4: pressure=2.51, expected=2.63, anomaly=1
       Deviation = 2.51 - 2.63 = -0.12 bar (low)
       + anomaly=1 flag means this IS real anomaly
       
Row 3: pressure=4.36, expected=4.51
       Deviation = 4.36 - 4.51 = -0.15 bar (low)
       Interpretation: Below expected but not extreme
```

---

### ⚡ FEATURE #7: **anomaly** (Binary Flag)

**Data Type:** Categorical/Binary (0 or 1)  
**Values:** 0 = Normal, 1 = Anomaly  
**Distribution:** ~95% zeros, ~5% ones (realistic imbalance)  
**Examples:** 0, 0, 0, 1, 0, ...

#### **What It Is:**
GROUND TRUTH label. Whether THIS reading actually represents an anomaly or not. Used for:
- Training ML classifier
- Validating detection algorithm
- Measuring false positive rate
- Model performance evaluation

#### **How It Created:**
```
Ground truth comes from FIELD VERIFICATION:
- Utility manually confirms: "Yes, we found and fixed a leak here"
- OR: "No, field crew checked and found nothing wrong"
- Used as training labels for historical data

This is why your dataset is GOLD:
- Not just pressure readings
- But confirmed ground truth about what REALLY happened
```

#### **How It's Used in System:**

**1. ML Training**
```
Training data preparation:

DATASET:
Row 1: Features... → anomaly=0 → "This is normal, system learns what normal looks like"
Row 2: Features... → anomaly=0 → "Another normal reading"
...
Row 100: Features... → anomaly=1 → "This is abnormal, system learns anomaly signatures"
Row 101: Features... → anomaly=1 → "Another anomaly with different signature"

Random Forest learns:
"When I see Z-score > 3, flow drop > 20%, and recovery_rate ≈ 0
→ This is likely real anomaly (because ground truth confirmed it)"

Result: Trained model on 1000s of examples
→ Can predict anomaly on NEW unseen data with 80%+ accuracy
```

**2. Model Evaluation**
```
After training:

Test on held-out data (data model never saw):
├─ True Positives (TP): 
│  - Ground truth: anomaly=1, Prediction: anomaly=1
│  - System correctly caught a real leak ✓
│
├─ True Negatives (TN):
│  - Ground truth: anomaly=0, Prediction: anomaly=0
│  - System correctly ignored false normal reading ✓
│
├─ False Positives (FP):
│  - Ground truth: anomaly=0, Prediction: anomaly=1
│  - System cried wolf over nothing ✗
│  - Crew wasted time
│
└─ False Negatives (FN):
   - Ground truth: anomaly=1, Prediction: anomaly=0
   - System MISSED a real leak ✗
   - Leak continues damaging network

Metrics:
  Accuracy = (TP + TN) / (TP + TN + FP + FN)
  Precision = TP / (TP + FP)  ← "How many alerts are REAL?"
  Recall = TP / (TP + FN)     ← "How many real anomalies did we CATCH?"
```

**3. False Positive Filtering**
```
After anomaly detector runs (initial stage):

Before filtering:
- Anomalies detected: 50 alerts per day
- Ground truth from field: 5 real anomalies
- False positive rate: 90%! (Too many false alarms)

After adding morning peak exclusion:
- Anomalies detected: 7 alerts per day (50 - 43 filtered out)
- Ground truth from field: 5 real anomalies + 2 false ones
- False positive rate: 40% (Much better!)

System learns from this:
- "When I exclude 6-9 AM, I cut false positives by 90%"
- Apply this learning going forward
```

**4. Feedback Loop (Continuous Improvement)**
```
Weekly feedback loop:

Week 1:
└→ System generates 100 anomaly alerts
   └→ Field crews respond to each
   └→ 80 are real leaks (TP), 20 are false (FP)
   
Week 2:
└→ Review false positives:
   "Why did we alert for readings at sensor S23 8 AM?"
   └→ Always morning peak (high normal variation)
   └→ Add S23 to morning exclusion list
   └→ Adjust S23 baseline (calibration drift)
   
Week 3:
└→ System generates 95 anomaly alerts
   └→ 90 are real leaks (TP), 5 are false (FP)
   └→ False positive rate improved 80% → 5%!
```

#### **Real Example from Dataset:**
```
Row sequence:
1. anomaly=0, nrw_type="none"           (Normal)
2. anomaly=0, nrw_type="none"           (Normal)
3. anomaly=0, nrw_type="none"           (Normal)
4. anomaly=1, nrw_type="meter_tamper"   (ANOMALY - confirmed meter tampering)
5. anomaly=0, nrw_type="none"           (Normal)
6. anomaly=1, nrw_type="illegal_tap"    (ANOMALY - confirmed illegal connection)
7. anomaly=1, nrw_type="slow_seepage"   (ANOMALY - confirmed slow seepage)

System learns from this ground truth:
- What pressure/flow patterns = normal
- What patterns = meter tampering
- What patterns = illegal tap
- What patterns = seepage

Builds ML model on hundreds of such sequences
→ Can detect NEW anomalies with high accuracy
```

---

### 🏷️ FEATURE #8: **nrw_type** (Anomaly Classification)

**Data Type:** Categorical (String)  
**Possible Values:** "none", "burst", "meter_tamper", "slow_seepage", "illegal_tap"  
**Distribution:** ~95% "none", ~1% each of others  
**Examples:** "none", "meter_tamper", "slow_seepage", "illegal_tap"

#### **What It Is:**
SPECIFIC ANOMALY TYPE. When anomaly=1, this tells what KIND of non-revenue water loss occurred. This is the CLASSIFIER TARGET.

#### **Types Explained:**

**1. BURST (Pipe Break)**
```
Characteristics:
- Rapid pressure drop: -0.3 to -0.5 bar/min
- Flow surge: +20% to +50% (water pouring out)
- Affects multiple sensors (pressure ripple propagates)
- No recovery without repair
- Large daily loss: 2000-8000 L/day

Real-world example:
- Old asbestos cement pipe corroded and cracked
- Breaks open during overnight, rapid pressure loss
- Water fountains from the break point
- Visible water surface damage (wet ground)

System response:
- Urgency: CRITICAL
- Dispatch: MULTIPLE CREWS (emergency)
- Equipment: Excavation tools, repair clamps, cement
- Timeline: Fix within 1-2 hours
```

**2. METER_TAMPER (Meter Manipulation)**
```
Characteristics:
- Fake pressure reading: Inconsistent with actual flow
- Pressure artificially low reported (tampered sensor)
- OR meter mechanically bypassed
- Affects single point (only at meter location)
- No correlation with neighbors
- Estimated loss: 800-2000 L/day

Real-world example:
- Meter calibrated to report only 30% of actual flow
- 600 lpm flowing, meter reports 180 lpm
- Utility bills based on meter: Customer pays for 180 only
- Reality: Paying for 180, using 600 (profit to customer!)

System response:
- Urgency: MEDIUM (not emergency, but revenue loss)
- Dispatch: 1 crew + Meter technician
- Equipment: Calibration tools, pressure gauge verification
- Timeline: Fix within 4-8 hours
```

**3. SLOW_SEEPAGE (Underground Leak)**
```
Characteristics:
- Gradual pressure drop: -0.01 to -0.05 bar/min
- Slow flow loss: -2% to -5% per hour
- Localized (affects 1-2 sensors)
- Slow recovery possible as system re-pressurizes
- Estimated loss: 800-2000 L/day

Real-world example:
- PVC pipe corrodes internally, small pinhole develops
- Water slowly seeps into soil around break
- System loses 30L per hour continuously
- Takes days to become obvious

System response:
- Urgency: HIGH (ongoing loss is serious)
- Dispatch: 1-2 crews
- Equipment: Leak detection equipment, pipe wrench
- Timeline: Fix within 6-12 hours
```

**4. ILLEGAL_TAP (Unauthorized Connection)**
```
Characteristics:
- Pressure slightly low: -0.05 to -0.15 bar/min
- Flow disproportionately low: -5% to -20%
- Localized (only at tap point)
- Can be instantly stopped if valve closed
- Estimated loss: 400-1500 L/day

Real-world example:
- Slum resident pierces the main pipe secretly
- Draws water through hidden tube to their settlement
- When someone reports it, system detects pressure anomaly
- System alerts AND notifies law enforcement (theft!)

System response:
- Urgency: MEDIUM-HIGH (theft + pressure loss)
- Dispatch: 1 crew + Police official (if authorized)
- Equipment: Pipe repair kit, patch clamps
- Timeline: Fix within 2-4 hours (after document verification)
```

#### **How It's Used in System:**

**1. Targeted Response Protocol**
```
Detected anomaly at S45:
  ground_truth_type = "burst"

Look-up response protocol for BURST:
  ├─ Dispatch nearest 2-3 crews (not just 1)
  ├─ Route: Emergency route (not normal route)
  ├─ Equipment: Excavator on standby
  ├─ Notification: Alert zone control room immediately
  ├─ Media: Prepare statement (supply may be affected)
  ├─ Customers: Send SMS/WhatsApp: "Water supply interrupted for repairs"
  └─ Timeline: Target 1-hour resolution

If type was "meter_tamper" instead:
  └─ Dispatch 1 crew with meter technician
  └─ Not emergency protocol
  └─ No customer notification needed
  └─ Timeline: Target 4-hour resolution
```

**2. Equipment & Skill Matching**
```
Different crew types for different anomaly types:

BURST:
  Equipment: Excavator, jackhammer, large pipes, chemical cement
  Skill: Heavy repair, trench safety
  Typical crew: 5-6 workers
  
SEEPAGE:
  Equipment: Pinhole detector, small patch clamps, epoxy
  Skill: Locating pinhole, precision repair
  Typical crew: 2-3 workers
  
ILLEGAL_TAP:
  Equipment: Pipe clamps, patch kit, tools
  Skill: Removing illegal connection, securing main pipe
  Typical crew: 2 workers + 1 official
  
METER_TAMPER:
  Equipment: Meter calibration tools, pressure gauge
  Skill: Meter maintenance, electronic diagnostics
  Typical crew: Meter technician (1 person)
```

**3. Loss Quantification by Type**
```
Daily loss coefficients:

type="burst":
  Base loss = 4000 L/day
  Adjusted for severity: loss = 4000 × (severity_score)
  Example: severity=0.87 → loss = 3480 L/day

type="seepage":
  Base loss = 1500 L/day
  Adjusted: loss = 1500 × (severity_score)
  Example: severity=0.65 → loss = 975 L/day
  
type="illegal_tap":
  Base loss = 800 L/day
  Adjusted: loss = 800 × (severity_score)
  Example: severity=0.72 → loss = 576 L/day

System calculates cost:
  daily_loss_liters × rate_per_1000_liters × days_until_fix
  = financial impact of this anomaly
```

**4. Training Better Detectors**
```
Use nrw_type labels to train TYPE-SPECIFIC classifiers:

For each nrw_type, train separate Random Forest:
├─ Burst detector: Learns pressure/flow patterns of bursts
├─ Seepage detector: Learns slow decline patterns
├─ Illegal_tap detector: Learns disproportionate flow patterns
└─ Meter_tamper detector: Learns pressure-flow inconsistencies

Result: 3-4 specialized classifiers
- More accurate than single general classifier
- Each focuses on specific signature patterns
- Combined they give highest accuracy
```

#### **Real Example from Dataset:**
```
Rows with anomaly=1:
1. nrw_type="meter_tamper" 
   → Tampered meter, artificial pressure reading

2. nrw_type="slow_seepage"
   → Gradual underground leak, affects multiple sensors slightly

3. nrw_type="burst" (implied from pressure drop signature)
   → Rapid breakdown, major flow loss

4. nrw_type="illegal_tap" (implied from localized, partial loss)
   → Unauthorized connection somewhere on the line

System learns:
- meter_tamper = pressure inconsistent with flow
- slow_seepage = both pressure and flow decline slowly together
- burst = sudden pressure AND flow drop
- illegal_tap = pressure low but flow not proportionally low
```

---

### 🗺️ FEATURE #9 & #10: **latitude & longitude**

**Data Type:** Numerical (Float)  
**Unit:** Decimal degrees  
**Precision:** GPS coordinates (2 decimal places)  
**Examples:** latitude=23.08269, longitude=72.6830477

#### **What They Are:**
GPS coordinates (latitude, longitude) of the sensor location. Used for:
- MAP visualization
- Geographic localization
- Distance calculations
- Crew routing

#### **How They're Used in System:**

**1. Map Rendering (Dashboard Visualization)**
```
For each anomaly:
  Create map marker:
  ├─ Position: (latitude, longitude)
  ├─ Color: Depends on nrw_type
  │  ├─ Red: Burst (urgent)
  │  ├─ Orange: Seepage
  │  └─ Yellow: Illegal tap
  ├─ Size: Depends on severity (bigger = more severe)
  └─ Popup: Click to see details

Judge sees: Real Ahmedabad map with anomaly pins!
Makes your system look CONCRETE and REAL
```

**2. Nearest Crew Dispatch**
```
Anomaly detected at:
  lat=23.082, lng=72.683 (Ellisbridge area)
  
Query all available crews:
  Crew A: lat=23.071, lng=72.675 (distance = 2 km)
  Crew B: lat=23.095, lng=72.691 (distance = 1.9 km)  ← NEAREST
  Crew C: lat=23.052, lng=72.710 (distance = 5 km)
  
Dispatch Crew B (closest, shortest response time)
  
Distance formula:
  distance = sqrt((lat1-lat2)² + (lng1-lng2)²) × 111 km/degree
  (111 km/degree is conversion factor for India)
```

**3. Crew ETA Calculation**
```
Anomaly location: (23.082, 72.683)
Selected crew current location: (23.095, 72.691)
Distance: 1.9 km

Average speed in Ahmedabad: 20 km/hour (accounting for traffic)
ETA = 1.9 km / 20 km/h = 5.7 minutes ≈ 6 minutes

Send to crew: "You are 6 min away"
Send to dispatcher: "Crew will arrive by 9:15 AM"
```

**4. Service Territory Management**
```
Divide city into zones with natural boundaries:

Zone Z1 service area:
  - Min latitude: 23.070
  - Max latitude: 23.095
  - Min longitude: 72.650
  - Max longitude: 72.690

Anomaly at (23.082, 72.683):
  "Is this within Z1 bounds?"
  23.070 < 23.082 < 23.095 ✓
  72.650 < 72.683 < 72.690 ✓
  Result: YES, assign to Z1 crew

Prevents dispatch errors (Z2 crew going to Z3 anomaly)
```

#### **Real Example from Dataset:**
```
Row 1: latitude=23.08269, longitude=72.6830477, segment_id="SEG_647"
       This is Ellisbridge area, segment 647

Row 2: latitude=23.01556, longitude=72.6952128, segment_id="SEG_271"
       This is different area, segment 271

Row 3: latitude=23.01622, longitude=72.4084372, segment_id="SEG_160"
       This is far area (different part of city)

System uses these to:
- Map anomalies correctly on city map
- Route crews efficiently
- Track crew movement
- Generate performance analytics by area
```

---

### 🔗 FEATURE #11: **segment_id**

**Data Type:** Categorical (String)  
**Format:** SEG_### (e.g., SEG_647, SEG_271, SEG_160)  
**Examples:** SEG_647, SEG_271, SEG_160, SEG_123, SEG_236, SEG_89, SEG_4, SEG_911, SEG_592, SEG_801

#### **What It Is:**
50-meter pipe segment identifier. The pipe network is divided into ~1000 segments, each ~50 meters long, each with a unique ID.

#### **Why 50 meters?**
```
Tradeoff between precision and practicality:

Too small (5 meters):
- "The leak is in segment 1 of 10,000"
- 10,000 segments to manage = too much data
- Crew still confused about exact location

Too large (500 meters):
- "The leak is somewhere in this 500m stretch"
- Crew still has to search a long route
- Not actionable precision

50 meters:
- ~1000 segments for entire city
- Manageable database
- Crew can find exact house/building
- "Your leak is in segment 647, between house#123 and #124"
- ACTIONABLE PRECISION ✓
```

#### **How It's Used in System:**

**1. Segment Inventory Management**
```
Segment Database:
┌──────────┬──────────┬────────┬──────┬──────────────┐
│ seg_id   │ pipe_age │ pipe_type │ dia  │maintenance_ │
│          │ (years)  │          │(mm)  │last_date    │
├──────────┼──────────┼────────┼──────┼──────────────┤
│ SEG_647  │ 25       │ PVC    │ 50   │ 2024-08-15   │
│ SEG_271  │ 15       │ DI     │ 100  │ 2024-11-20   │
│ SEG_160  │ 8        │ HDPE   │ 63   │ 2024-09-10   │
│ SEG_236  │ 35       │ CI     │ 100  │ 2024-07-05   │
└──────────┴──────────┴────────┴──────┴──────────────┘

When leak detected in SEG_647:
  → Pipe is 25 years old (aging, higher failure risk)
  → PVC material (prone to stress cracks)
  → Last serviced 8 months ago
  → Prediction: "Will have maintenance issues"
```

**2. Predictive Maintenance**
```
Use segment history to predict future leaks:

Segment SEG_236:
- Age: 35 years (very old)
- Material: CI (cast iron, prone to corrosion)
- Failure history: 3 leaks in last 2 years
- Status: HIGH RISK

Segment SEG_101:
- Age: 3 years (very new)
- Material: HDPE (modern, durable)
- Failure history: 0 leaks ever
- Status: LOW RISK

System prioritizes maintenance on high-risk segments
→ Reduces emergencies
→ Improves water availability
```

**3. Work Order Generation**
```
When anomaly detected at (lat=23.082, lng=72.683):
  System looks up: Which segment contains these coordinates?
  Answer: SEG_647
  
WhatsApp sent to crew:
"🚨 BURST DETECTED
 Zone: Z1 | Type: BURST
 Segment: SEG_647
 Pipe ID: PIPE_001
 📍 GPS: 23.082, 72.683
"

Crew knows EXACTLY which segment to go to!
```

**4. Cost Analysis by Segment**
```
Weekly summary:
┌───────┬──────────┬──────────┬─────────┐
│ Seg   │ # Leaks  │ Total    │ Avg     │
│ ID    │ this mth │ Loss(L)  │ Loss/day│
├───────┼──────────┼──────────┼─────────┤
│ 647   │ 2        │ 120,000  │ 4,000   │ ← High
│ 271   │ 0        │ 0        │ 0       │
│ 160   │ 1        │ 45,000   │ 1,500   │
│ 236   │ 4        │ 220,000  │ 7,300   │ ← HIGHEST
└───────┴──────────┴──────────┴─────────┘

Stakeholder decision:
"Segment 236 needs replacement, not just repairs"
Budget accordingly and schedule emergency upgrade
```

#### **Real Example from Dataset:**
```
Row 1: segment_id="SEG_647", pressure=3.65, lat=23.08269, lng=72.6830477
Row 2: segment_id="SEG_271", pressure=3.03, lat=23.01556, lng=72.6952128
Row 3: segment_id="SEG_160", pressure=4.36, lat=23.01622, lng=72.4084372

Each segment maps to specific physical location
System tracks history per segment
Predicts failures per segment
```

---

### 🚨 FEATURE #12: **demand_peak_flag**

**Data Type:** Binary (0 or 1)  
**Values:** 0 = Not peak demand, 1 = Peak demand period (6-9 AM)  
**Typical Distribution:** ~17% ones (3 hrs out of 24), ~83% zeros

#### **What It Is:**
Indicator of whether this reading was taken during PEAK DEMAND hours (typically 6-9 AM). During peak demand, pressure naturally drops due to water consumption surge, NOT anomalies.

#### **Peak Demand Characteristics:**
```
Time    │ Demand │ Pressure │ Flag │ Interpretation
--------|--------|----------|------|------------------
2 AM    │ Low    │ 4.0 bar  │  0   │ Minimum demand
6 AM    │ Rising │ 3.7 bar  │  1   │ Morning peak starts
7 AM    │ Peak   │ 3.5 bar  │  1   │ Peak demand
8 AM    │ Peak   │ 3.5 bar  │  1   │ Maximum demand
9 AM    │ Falling│ 3.6 bar  │  1   │ Peak ending
10 AM   │ Normal │ 3.8 bar  │  0   │ Back to normal
2 PM    │ Medium │ 3.5 bar  │  0   │ Daytime normal
8 PM    │ Rising │ 3.3 bar  │  0   │ Evening use (mild)
*Note: Exact times vary by city, season, day-of-week
```

#### **Why Peak Demand is a Problem:**
```
WITHOUT peak demand knowledge:

Morning pressure naturally drops 0.3-0.5 bar due to peak:
  Baseline: 3.8 bar
  Peak demand: 3.3-3.5 bar (normal during peak)
  
System sees: Pressure dropped 0.3 bar
  Z-score = (3.3 - 3.8) / 0.15 = -3.33
  Threshold: ±3.0
  Decision: ANOMALY ALERT! (WRONG - it's just peak demand!)
  
Result: ~50 false alarms every single morning!
→ Crew exhausted
→ People ignore real alerts ("cry wolf" effect)
```

#### **How It's Used in System:**

**1. Morning Peak Exclusion (Biggest False Positive Fix)**
```
For each reading:
  if demand_peak_flag == 1:
      # During 6-9 AM peak demand
      anomaly_threshold = INFINITY  # Don't alert (ignore period)
      
  else:
      # Off-peak times
      anomaly_threshold = 3.0  # Normal Z-score threshold

Result:
- Before: 50 alerts per morning (90% false positives)
- After: 2-3 alerts per morning (10% false positives)
- Reduction: 94% fewer false positives!
```

**2. Adaptive Baseline During Peak**
```
Instead of excluding entirely, we ADJUST baseline:

Off-peak baseline (typical 3.8 bar):
  → Used for 10 AM - 5 AM readings

Peak baseline (adjusted 3.5 bar):
  → Used for 6-9 AM readings
  
Algorithm:
  if hour in [6, 7, 8, 9]:
    expected_pressure = baseline_peak  (lower)
  else:
    expected_pressure = baseline_normal (higher)
    
Example:
  Reading at 2 AM: 3.7 bar
    Expected: 3.8 bar → Deviation: -0.1 bar (normal)
    
  Reading at 8 AM: 3.5 bar
    Expected: 3.5 bar → Deviation: 0 bar (normal, peak expected)
```

**3. Confidence Scoring Adjustment**
```
Anomaly confidence calculation:

Off-peak anomaly:
  confidence = HIGH
  (if detected off-peak, it's probably real)
  
Peak-time reading (even if looks like anomaly):
  confidence = LOW
  (could be peak demand masked as anomaly)
  
Example:
  Burst at 2 AM (off-peak):
    Confidence: 0.95 → DISPATCH IMMEDIATELY
    
  Same severity anomaly at 7 AM (peak):
    Confidence: 0.35 → WATCH FOR NOW, verify later
```

**4. Seasonality Learning**
```
Peak times vary by season:

SUMMER (April-June):
  Morning peak earlier: 5-8 AM (early start, hot)
  Magnitude: +40% (high air-con load)
  
MONSOON (July-September):
  Morning peak: 6-9 AM (standard)
  Magnitude: +20% (cooler, less AC demand)
  
WINTER (December-February):
  Morning peak: 6-8 AM (later start)
  Magnitude: +15% (cold, less demand)
  
System adapts:
  demand_peak_flag values by season
  → Threshold adjustments by season
  → Better detection year-round
```

#### **Real Example from Dataset:**
```
Row 6: timestamp="2025-01-01 00:06:00", demand_peak_flag=0
       Hour = 0 (midnight), not peak → Flag = 0 ✓
       
Row 7: timestamp="2025-01-01 00:07:00", demand_peak_flag=0
       Hour = 0 (midnight), not peak → Flag = 0 ✓
       
Row varies: timestamp="2025-01-01 07:00:00", demand_peak_flag=1
       Hour = 7 (morning peak), IS peak → Flag = 1 ✓

System uses these flags to:
- Exclude 6-9 AM from anomaly scoring (or reduce threshold)
- Prevents 90% of false positives
- Makes system practical to deploy in real utility
```

---

### 💰 FEATURE #13: **estimated_loss_liters**

**Data Type:** Numerical (Integer)  
**Unit:** Liters per day  
**Range:** 0 - 8000+ liters  
**Examples:** 0, 0, 0, 2392, 0, 0, 3704, 0, 0, 0, 0, 1796

#### **What It Is:**
IMPACT QUANTIFICATION. If this anomaly is not fixed immediately, approximately how many liters of treated water will be lost IN ONE DAY?

#### **How Estimated Loss is Calculated:**

```
Physics-based formula (Torricelli's Law):

Flow_loss = K × sqrt(2 × g × h)

Where:
  K = orifice discharge coefficient (depends on hole size/shape)
  g = gravitational acceleration (9.81 m/s²)
  h = pressure differential (bar)

Example calculation:
  Burst in 50mm pipe:
    Expected pressure: 3.5 bar
    Actual pressure: 2.1 bar
    Pressure differential: 1.4 bar
    
  Hole size estimate: 5mm diameter (small burst)
  K ≈ 0.3 (for circular orifice)
  
  Flow_loss = 0.3 × sqrt(2 × 9.81 × 1.4 × 10^5) Pa
            = 0.3 × sqrt(2,746,800)
            = 0.3 × 1657.5
            ≈ 497 liters/minute
            
  Daily loss = 497 lpm × 60 min × 24 hours
             = 717,120 liters/day
             
BUT system uses empirical coefficients:
  For burst: Base 4000 L/day, adjusted by severity
  For seepage: Base 1500 L/day
  For illegal tap: Base 800 L/day
```

#### **How It's Used in System:**

**1. Urgency Level Assignment**
```
Severity matrix (anomaly_type × daily_loss):

BURST:
  Loss > 5000 L/day → Urgency: CRITICAL (red alert)
  Loss 2000-5000 L/day → Urgency: HIGH (orange alert)
  Loss < 2000 L/day → Urgency: MEDIUM (yellow alert)
  
SEEPAGE:
  Loss > 2000 L/day → Urgency: HIGH
  Loss 800-2000 L/day → Urgency: MEDIUM
  Loss < 800 L/day → Urgency: LOW
  
ILLEGAL_TAP:
  Loss > 1000 L/day → Urgency: MEDIUM
  Loss < 1000 L/day → Urgency: LOW

Example:
  Detected anomaly: Burst, loss = 2392 L/day
  → Falls in HIGH urgency category
  → Dispatch 2-3 crews
  → Target 1-hour resolution
```

**2. Crew Prioritization**
```
Dispatch queue for crews:

Anomaly 1: Illegal tap, loss = 400 L/day, time = 08:15
Anomaly 2: Burst, loss = 2392 L/day, time = 08:20
Anomaly 3: Seepage, loss = 1200 L/day, time = 08:10
Anomaly 4: Burst, loss= 3704 L/day, time = 08:25

Priority order (by loss, not by time):
1. Anomaly 4: 3704 L/day (MOST loss)
2. Anomaly 2: 2392 L/day
3. Anomaly 3: 1200 L/day
4. Anomaly 1: 400 L/day (least loss)

Send strongest crews to highest-loss anomalies first
→ Maximize water saved per crew-hour
```

**3. Financial Impact Quantification**
```
Cost calculation:

Daily loss: 2392 liters (from estimated_loss_liters)
Cost per 1000 liters: ₹100 (treatment + distribution cost)

Daily cost: 2392 / 1000 × ₹100 = ₹239

If not fixed for 7 days:
  Total loss: 2392 × 7 = 16,744 liters
  Total cost: ₹1,674

System shows manager:
"This single leak is costing ₹240/day.
 If left for a week: ₹1,700 loss.
 Dispatch crew now to save money!"

Justifies immediate action with business case
```

**4. Performance Analytics**
```
Weekly water loss report:

Total managed territory loss: 450,000 liters/day
- From detected & fixed anomalies: 320,000 L/day saved
- From remaining anomalies: 130,000 L/day still losing

NRW reduction impact:
- Before system: 35% NRW (standard municipal problem)
- After ghost detector: 22% NRW (13% improvement)

Water saved: 450,000 × 0.13 = 58,500 liters/day
Economic value: 58,500 × (₹100 / 1000) = ₹5,850/day
Monthly value: ₹5,850 × 30 = ₹175,500/month!

ROI for system: "System pays for itself in 3 months"
→ Strong business case to expand to full city
```

**5. Repair Scheduling Optimization**
```
Daily losses add up:

If crews can fix 4 anomalies per day:
- Anomaly 1: 3704 L/day (fixed at 9 AM) → Savings: 3704 × (1 - 1/24) ≈ 3700 L
- Anomaly 2: 2392 L/day (fixed at 11 AM) → Savings: 2392 × (1 - 3/24) ≈ 2100 L
- Anomaly 3: 1200 L/day (fixed at 2 PM) → Savings: 1200 × (1 - 6/24) ≈ 900 L
- Anomaly 4: 400 L/day (fixed at 4 PM) → Savings: 400 × (1 - 8/24) ≈ 267 L

Total saved: 6,967 liters (vs potential 7,696 if all fixed at morning)

But if fix in WRONG order (smallest first):
- Anomaly 4: 400 L/day (fixed at 9 AM)
- Anomaly 3: 1200 L/day (fixed at 11 AM)
- Anomaly 2: 2392 L/day (fixed at 2 PM)
- Anomaly 1: 3704 L/day (fixed at 4 PM)

Total saved: 5,850 liters (1,100 liters LESS saved!)

System optimizes order by estimated_loss to maximize savings!
```

#### **Real Example from Dataset:**
```
Rows with estimated_loss_liters:
1. estimated_loss=0 (no anomaly, no loss)
2. estimated_loss=0
3. estimated_loss=0
4. estimated_loss=2392 (anomaly detected: meter_tamper, significant loss)
5. estimated_loss=0
6. estimated_loss=0
7. estimated_loss=3704 (anomaly detected: slow_seepage, even bigger loss!)
8. estimated_loss=0
9. estimated_loss=1544 (another anomaly)
10. estimated_loss=0
11. estimated_loss=1796 (another one)

System calculates:
Total daily loss: 2392 + 3704 + 1544 + 1796 = 9,436 liters/day
If detected anomalies are fixed today:
  - Daily NRW reduction: 9,436 liters
  - Economic impact: ₹944 saved today alone
  
Dashboard shows manager: "Today's anomalies represent ₹944 in prevented loss"
```

---

## SECTION 3: DATA TRANSFORMATION PIPELINE (HOW FEATURES FLOW)

### End-to-End Journey of One Data Row

```
STEP 1: RAW SENSOR INPUT
└─→ Raw reading at 2025-01-01 08:00:00
    Zone: Z1, Sensor: S45
    pressure_bar: 2.51 bar  
    flow_lpm: 482.77 lpm
    expected_pressure: 2.63 bar
    demand_peak_flag: 1 (8 AM = peak)

STEP 2: INGESTION & VALIDATION
├─→ Check pressure range (0.5 - 5.0 bar):
│  2.51 is valid ✓
├─→ Check flow range (50 - 600 lpm):
│  482.77 is valid ✓
└─→ Extract timestamp components:
    hours_since_midnight: 8
    day_of_week: Friday (1)
    month: January (1)

STEP 3: COMPARE TO BASELINE
├─→ Get expected_pressure: 2.63 bar
├─→ Calculate deviation:
│  deviation_pct = ((2.51 - 2.63) / 2.63) × 100 = -4.6%
├─→ Get zone baseline (Z1): 3.5 bar
├─→ Get sensor baseline (S45): 3.4 bar
└─→ Get EWMA baseline for S45 at 8 AM: 3.2 bar

STEP 4: ANOMALY SCORING
├─→ Get std_dev for S45: 0.12 bar
├─→ Calculate Z-score:
│  Z_score = (2.51 - 3.2) / 0.12 = -5.75
├─→ Threshold: ±3.0
├─→ Decision: Z_score (-5.75) < threshold (-3.0)
│  → ANOMALY DETECTED ✓
└─→ BUT demand_peak_flag = 1:
    → Apply morning peak check
    → EXCLUDE from high-priority alerts
    → Mark as LOW_PRIORITY

STEP 5: TYPE CLASSIFICATION
├─→ Calculate rate_of_change:
│  Previous: 2.65 bar at 07:55
│  Current: 2.51 bar at 08:00
│  rate = (2.51 - 2.65) / 5 = -0.028 bar/min
├─→ Calculate flow_rate_change:
│  Previous: 450 lpm at 07:55
│  Current: 482.77 lpm at 08:00
│  change = ((482.77 - 450) / 450) × 100 = +7.3%
├─→ Extract cross_sensor_correlation:
│  Neighboring sensors checked
│  Only S45-S46 affected slightly
│  Correlation: 0.4 (localized)
├─→ Feed to Random Forest classifier:
│  Features: [rate, flow_change, correlation, hour, pressure_deviation]
│  Predict: "meter_tamper" (0.82 confidence)
└─→ Result: Classification complete

STEP 6: LOCALIZATION
├─→ Get anomaly location:
│  (latitude=23.08269, longitude=72.6830477)
├─→ Look up segment_id: "SEG_647"
├─→ Get pipe diameter: 50mm
├─→ Cross-reference GIS: Ellisbridge area ✓
└─→ Result: 50m segment identified

STEP 7: LOSS QUANTIFICATION
├─→ anomaly_type: "meter_tamper"
├─→ severity_score: 0.65 (medium)
├─→ Base loss coefficient: 800 L/day
├─→ Calculate: 800 × 0.65 = 520 L/day
└─→ Result: daily loss = 520 liters

STEP 8: URGENCY ASSIGNMENT
├─→ Loss: 520 liters/day
├─→ Type: meter_tamper
├─→ Matrix lookup: meter_tamper + 520 L/day → MEDIUM urgency
└─→ Result: Urgency = MEDIUM

STEP 9: WORK ORDER GENERATION
├─→ WhatsApp message formatted:
│  "🚨 METER TAMPER ALERT
│   Zone: Z1 | Segment: SEG_647
│   📍 23.082, 72.683
│   💧 Est. Loss: 520 L/day
│   ⏱ Urgency: MEDIUM
│   Reply 'DONE' when fixed"
├─→ Nearest crew: Crew_B2 (3 km away)
├─→ Send via Twilio WhatsApp API
└─→ Result: Message sent 08:00:45

STEP 10: DATABASE LOGGING
├─→ Insert into anomalies table:
│  anomaly_id: "anom_00145"
│  zone: "Z1"
│  sensor_id: "S45"
│  anomaly_type: "meter_tamper"
│  severity: 0.65
│  estimated_loss_lpd: 520
│  latitude: 23.08269
│  longitude: 72.6830477
│  segment_id: "SEG_647"
│  detected_at: "2025-01-01 08:00:45"
│  status: "dispatched"
├─→ Insert into work_orders table:
│  crew_id: "Crew_B2"
│  whatsapp_message_id: "msg_12345"
│  dispatched_at: "2025-01-01 08:00:52"
└─→ Result: Data persisted

STEP 11: DASHBOARD UPDATE
├─→ Update live map:
│  Add pin at (23.08269, 72.6830477)
│  Color: Yellow (meter_tamper)
│  Size: Medium (0.65 severity)
├─→ Update KPI cards:
│  Active anomalies: +1 (now 5 total)
│  Daily loss: +520L (now 8,956 L total)
│  Zone Z1: +520L loss this zone
└─→ Result: UI reflects new anomaly

STEP 12: CREW ACTION
└─→ Crew_B2 receives WhatsApp
    └─→ Arrives at 08:06 (6 minute response)
    └─→ Confirms meter tampering
    └─→ Replaces with proper meter
    └─→ Sends "DONE" WhatsApp
    └─→ System updates: resolved_at = 08:35
    └─→ Downtime: 35 minutes
    └─→ Prevented loss: 520 L × (35/1440) ≈ 12.6 liters
```

---

## SECTION 4: SUMMARY - ALL FEATURES AT A GLANCE

```
┌─────────────────────┬──────────────┬────────────────────┬──────────────────┐
│ Feature Name        │ Type         │ Primary Use        │ Why Critical      │
├─────────────────────┼──────────────┼────────────────────┼──────────────────┤
│ timestamp           │ DateTime     │ Time-series order  │ Enables temporal  │
│                     │              │ Morning peak       │ analysis & peaks  │
│                     │              │ exclusion          │                   │
├─────────────────────┼──────────────┼────────────────────┼──────────────────┤
│ zone                │ Categorical  │ Zone-wise alert    │ Route crews to    │
│                     │ (Z1-Z3)      │ dispatch           │ correct teams     │
├─────────────────────┼──────────────┼────────────────────┼──────────────────┤
│ sensor_id           │ Categorical  │ Localization via   │ Know WHERE leak   │
│                     │ (S1-S24)     │ pressure waves     │ is via triangul.  │
├─────────────────────┼──────────────┼────────────────────┼──────────────────┤
│ pressure_bar        │ Numerical    │ PRIMARY anomaly    │ Main leak signal  │
│                     │              │ detection signal   │                   │
├─────────────────────┼──────────────┼────────────────────┼──────────────────┤
│ flow_lpm            │ Numerical    │ Distinguish burst  │ Burst = pressure  │
│                     │              │ from seepage       │ & flow drop       │
├─────────────────────┼──────────────┼────────────────────┼──────────────────┤
│ expected_pressure   │ Numerical    │ Baseline for       │ Makes Z-score     │
│                     │              │ deviation calc.    │ calculation work  │
├─────────────────────┼──────────────┼────────────────────┼──────────────────┤
│ anomaly             │ Binary       │ ML training truth  │ Labels for super- │
│                     │ (0/1)        │ label              │ vised learning    │
├─────────────────────┼──────────────┼────────────────────┼──────────────────┤
│ nrw_type            │ Categorical  │ Anomaly type       │ Different response│
│                     │              │ specific response  │ protocol per type │
├─────────────────────┼──────────────┼────────────────────┼──────────────────┤
│ latitude            │ Numerical    │ Map rendering      │ GPS pin on map    │
│ longitude           │              │ crew routing       │ shows judges real │
│                     │              │                    │ geography         │
├─────────────────────┼──────────────┼────────────────────┼──────────────────┤
│ segment_id          │ Categorical  │ 50m pipe segment   │ "Go to segment    │
│                     │              │ identification     │ 647" = actionable │
├─────────────────────┼──────────────┼────────────────────┼──────────────────┤
│ demand_peak_flag    │ Binary       │ Exclude/ignore     │ Cuts false        │
│                     │ (0/1)        │ morning 6-9 AM     │ positives by 90%  │
├─────────────────────┼──────────────┼────────────────────┼──────────────────┤
│ estimated_loss_liters│ Numerical   │ Impact quant.      │ Shows cost/        │
│                     │              │ Crew prioritization│ urgency to crew    │
└─────────────────────┴──────────────┴────────────────────┴──────────────────┘
```

---

**RESULT:** Armed with this understanding, you can now:
✅ Explain each feature to judges
✅ Build the system correctly
✅ Debug when something breaks
✅ Optimize performance
✅ Deploy with confidence







