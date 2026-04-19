"""
Backend smoke tests.
Run: pytest tests -v  (from backend/ directory)
"""
import os
import sys
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("DATABASE_URL", "sqlite:///./test.db")

from app.main import app
from app.database import Base, get_db
from app.models import User, Anomaly
from app.models.user import UserRole
from app.utils.security import hash_password


SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_teardown():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def _make_user(username: str = "engineer", role: UserRole = UserRole.engineer, zone: str | None = None) -> int:
    db = TestingSessionLocal()
    try:
        user = User(
            username=username,
            email=f"{username}@example.com",
            password_hash=hash_password("testpass"),
            role=role,
            zone_assigned=zone,
            phone_number="+919876543210",
            is_active=True,
        )
        db.add(user)
        db.commit()
        return user.id
    finally:
        db.close()


class TestAuth:
    def test_login_success(self):
        _make_user("testuser")
        response = client.post("/api/auth/login", json={"username": "testuser", "password": "testpass"})
        assert response.status_code == 200
        body = response.json()
        assert "access_token" in body
        assert body["user"]["username"] == "testuser"

    def test_login_invalid_credentials(self):
        response = client.post("/api/auth/login", json={"username": "invalid", "password": "wrong"})
        assert response.status_code == 401


class TestHealth:
    def test_health_check(self):
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json()["status"] in ("healthy", "degraded")


class TestAnomalies:
    def test_list_anomalies_requires_auth(self):
        response = client.get("/api/anomalies")
        assert response.status_code == 401

    def test_list_anomalies_authed(self):
        _make_user("engineer_t", role=UserRole.engineer)
        login = client.post("/api/auth/login", json={"username": "engineer_t", "password": "testpass"})
        assert login.status_code == 200
        token = login.json()["access_token"]
        resp = client.get("/api/anomalies", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()
        assert "anomalies" in data
