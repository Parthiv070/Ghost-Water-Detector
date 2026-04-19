from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from ..database import get_db
from ..models.user import User
from ..schemas.auth import (
    LoginRequest, TokenResponse, RefreshRequest, AccessTokenResponse,
    MessageResponse, UserInfo,
)
from ..services.auth_service import get_current_user
from ..utils.security import (
    verify_password, create_access_token, create_refresh_token, decode_token,
)
from ..utils.redis_client import get_redis
from ..utils.audit import log_action
from ..middleware.rate_limit import limiter

router = APIRouter(prefix="/api/auth", tags=["auth"])

FAIL_WINDOW_SEC = 15 * 60
MAX_FAILURES = 5


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)):
    redis = get_redis()
    key = f"login_fail:{payload.username}"
    failures = 0
    
    if redis:
        try:
            failures = int(redis.get(key) or 0)
        except Exception:
            failures = 0
            
    if failures >= MAX_FAILURES:
        raise HTTPException(status_code=429, detail="Too many login attempts, try after 15 min")

    user = db.query(User).filter(User.username == payload.username).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        if redis:
            try:
                redis.incr(key)
                redis.expire(key, FAIL_WINDOW_SEC)
            except Exception:
                pass
        raise HTTPException(status_code=401, detail="Invalid username or password")

    if not user.is_active:
        raise HTTPException(status_code=401, detail="Account inactive")

    if redis:
        try:
            redis.delete(key)
        except Exception:
            pass

    access, expires_in = create_access_token(user.id, user.role.value, user.zone_assigned)
    refresh = create_refresh_token(user.id)

    log_action(db, user.id, "login", {"ip": request.client.host if request.client else None})
    db.commit()

    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        user=UserInfo(id=user.id, username=user.username, role=user.role.value, zone=user.zone_assigned),
        expires_in=expires_in,
    )


@router.post("/refresh-token", response_model=AccessTokenResponse)
@limiter.limit("30/minute")
def refresh_token(request: Request, payload: RefreshRequest, db: Session = Depends(get_db)):
    try:
        decoded = decode_token(payload.refresh_token)
    except ValueError:
        raise HTTPException(status_code=401, detail="Refresh token invalid or expired")

    if decoded.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid token")

    user_id = int(decoded.get("sub", 0))
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="User no longer exists")
    if not user.is_active:
        raise HTTPException(status_code=401, detail="Account inactive")

    access, expires_in = create_access_token(user.id, user.role.value, user.zone_assigned)
    return AccessTokenResponse(access_token=access, expires_in=expires_in)


@router.post("/logout", response_model=MessageResponse)
def logout(current: User = Depends(get_current_user), db: Session = Depends(get_db)):
    log_action(db, current.id, "logout")
    db.commit()
    return MessageResponse(message="Logged out successfully")


@router.get("/me", response_model=UserInfo)
def me(current: User = Depends(get_current_user)):
    return UserInfo(id=current.id, username=current.username, role=current.role.value, zone=current.zone_assigned)
