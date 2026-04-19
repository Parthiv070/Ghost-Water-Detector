"""
Database seeding script - Initialize demo data for testing.
Run: python -m scripts.seed_db  (from backend/ directory)
"""
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import Base, SessionLocal, engine
from app.models import User, PressureReading, Anomaly, BaselineStats
from app.models.user import UserRole
from app.utils.security import hash_password


def seed_database() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        if db.query(User).count() > 0:
            print("Database already seeded. Skipping.")
            return

        print("Seeding database...")

        users = [
            User(
                username="admin",
                email="admin@ghostwater.dev",
                password_hash=hash_password("admin123"),
                role=UserRole.admin,
                zone_assigned=None,
                phone_number="+919876543210",
                is_active=True,
            ),
            User(
                username="engineer",
                email="engineer@ghostwater.dev",
                password_hash=hash_password("engineer123"),
                role=UserRole.engineer,
                zone_assigned=None,
                phone_number="+919876543211",
                is_active=True,
            ),
            User(
                username="crew_b1",
                email="crew_b1@ghostwater.dev",
                password_hash=hash_password("crew123"),
                role=UserRole.crew,
                zone_assigned="Z1",
                phone_number="+919876543220",
                is_active=True,
            ),
            User(
                username="crew_b2",
                email="crew_b2@ghostwater.dev",
                password_hash=hash_password("crew123"),
                role=UserRole.crew,
                zone_assigned="Z2",
                phone_number="+919876543221",
                is_active=True,
            ),
            User(
                username="crew_b3",
                email="crew_b3@ghostwater.dev",
                password_hash=hash_password("crew123"),
                role=UserRole.crew,
                zone_assigned="Z3",
                phone_number="+919876543222",
                is_active=True,
            ),
        ]
        db.add_all(users)
        db.commit()
        print(f"Created {len(users)} users")

        zones = ["Z1", "Z2", "Z3"]
        baselines = [
            BaselineStats(
                zone=zone,
                sensor_id=f"{zone}_S{sensor_id}",
                ewma_pressure=Decimal("3.50"),
                ewma_std_dev=Decimal("0.15"),
                sample_count=0,
            )
            for zone in zones
            for sensor_id in range(1, 9)
        ]
        db.add_all(baselines)
        db.commit()
        print(f"Created {len(baselines)} baseline stats")

        readings: list[PressureReading] = []
        now = datetime.now(timezone.utc)
        start_time = now - timedelta(hours=24)

        for zone in zones:
            for sensor_id in range(1, 9):
                current_time = start_time
                while current_time < now:
                    hour = current_time.hour
                    if 6 <= hour <= 9:
                        base_pressure = 3.2 + random.uniform(-0.2, 0.2)
                    elif 18 <= hour <= 21:
                        base_pressure = 3.1 + random.uniform(-0.2, 0.2)
                    else:
                        base_pressure = 3.6 + random.uniform(-0.1, 0.1)

                    readings.append(
                        PressureReading(
                            timestamp=current_time,
                            zone=zone,
                            sensor_id=f"{zone}_S{sensor_id}",
                            pressure_bar=Decimal(f"{max(0.5, base_pressure + random.uniform(-0.3, 0.3)):.2f}"),
                            flow_lpm=Decimal(f"{random.uniform(250, 450):.2f}"),
                            expected_pressure_bar=Decimal("3.50"),
                            latitude=Decimal(f"{23.082 + random.uniform(-0.01, 0.01):.6f}"),
                            longitude=Decimal(f"{72.683 + random.uniform(-0.01, 0.01):.6f}"),
                            segment_id=f"SEG_{zone}_{sensor_id}",
                            demand_peak_flag=(6 <= hour <= 9) or (18 <= hour <= 21),
                            interpolated=False,
                        )
                    )
                    current_time += timedelta(minutes=15)

        for i in range(0, len(readings), 1000):
            db.add_all(readings[i : i + 1000])
            db.commit()
        print(f"Created {len(readings)} pressure readings")

        anomalies: list[Anomaly] = []
        for _ in range(6):
            zone = random.choice(zones)
            ts = now - timedelta(hours=random.randint(1, 20))
            sid = random.randint(1, 8)
            anomalies.append(
                Anomaly(
                    timestamp=ts,
                    zone=zone,
                    sensor_id=f"{zone}_S{sid}",
                    pressure_value=Decimal(f"{random.uniform(1.5, 2.8):.2f}"),
                    baseline_pressure=Decimal("3.50"),
                    z_score=Decimal(f"{random.uniform(-5, -3.5):.2f}"),
                    severity_score=Decimal(f"{random.uniform(0.7, 0.95):.2f}"),
                    pressure_rate_of_change=Decimal(f"{random.uniform(-0.2, -0.05):.4f}"),
                    detected=True,
                    nrw_type=random.choice(["burst", "seepage", "illegal_tap"]),
                    confidence_score=Decimal(f"{random.uniform(0.65, 0.95):.2f}"),
                    latitude=Decimal(f"{23.082 + random.uniform(-0.01, 0.01):.6f}"),
                    longitude=Decimal(f"{72.683 + random.uniform(-0.01, 0.01):.6f}"),
                    segment_id=f"SEG_{zone}_{sid}",
                    estimated_loss_lpd=random.randint(800, 4000),
                    status=random.choice(["detected", "classified", "localized"]),
                )
            )
        db.add_all(anomalies)
        db.commit()
        print(f"Created {len(anomalies)} sample anomalies")

        print("\nDatabase seeding complete.")
        print("\nDemo credentials:")
        print("  admin      / admin123")
        print("  engineer   / engineer123")
        print("  crew_b1    / crew123  (Zone Z1)")
        print("  crew_b2    / crew123  (Zone Z2)")
        print("  crew_b3    / crew123  (Zone Z3)")

    except Exception as exc:
        db.rollback()
        print(f"Error seeding database: {exc}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
