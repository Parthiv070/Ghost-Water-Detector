import time
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from ..database import get_db
from ..utils.redis_client import get_redis

router = APIRouter()


@router.get("/health")
async def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception as e:
        db_status = f"error: {e}"

    redis = get_redis()
    redis_status = "ok" if redis is not None else "unavailable"

    overall = "healthy" if db_status == "ok" else "degraded"
    return {
        "status": overall,
        "database": db_status,
        "cache": redis_status,
        "timestamp": time.time(),
        "service": "Ghost Water Detector API",
        "version": "1.0.0",
    }


@router.get("/health/detailed")
async def detailed_health(db: Session = Depends(get_db)):
    checks: dict[str, str] = {"api": "ok"}
    try:
        db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as e:
        checks["database"] = str(e)

    redis = get_redis()
    checks["cache"] = "ok" if redis is not None else "unavailable"

    overall = "healthy" if checks["database"] == "ok" else "degraded"
    return {"status": overall, "checks": checks, "version": "1.0.0", "timestamp": time.time()}
