"""
Ghost Water Detector - Backend Main Application
Production-ready FastAPI application
"""
import time
from contextlib import asynccontextmanager

import socketio
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.config import get_settings
from app.database import Base, engine
from app.routes import auth, anomalies, dispatch, webhooks, dashboard, health
from app.middleware.rate_limit import limiter, rate_limit_exceeded_handler
from app.services.websocket_manager import sio
from app.utils.logger import setup_logger
from app.utils.exceptions import APIException

logger = setup_logger("ghost_water_detector")
settings = get_settings()

Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Ghost Water Detector starting up...")
    logger.info(f"Database: {settings.database_url}")
    logger.info(f"CORS Origins: {settings.cors_origins_list}")
    yield
    logger.info("Ghost Water Detector shutting down...")


app = FastAPI(
    title="Ghost Water Detector API",
    description="Real-time water leak detection and dispatch system",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=[
        "localhost", "127.0.0.1", "testserver",
        "*.railway.app", "*.vercel.app",
        "*.ngrok-free.app", "*.ngrok-free.dev", "*.ngrok.io",
    ],
)


@app.exception_handler(APIException)
async def api_exception_handler(request: Request, exc: APIException):
    logger.error(f"API Error: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "error_code": exc.error_code},
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    if request.url.path not in ("/api/health",):
        logger.debug(f"{request.method} {request.url.path} -> {response.status_code} ({time.time()-start:.3f}s)")
    return response


app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(auth.router)
app.include_router(anomalies.router)
app.include_router(dispatch.router)
app.include_router(dashboard.router)
app.include_router(webhooks.router)


@app.get("/")
async def root():
    return {
        "message": "Ghost Water Detector API",
        "version": "1.0.0",
        "docs": "/docs",
        "status": "running",
    }


@app.get("/api/version")
async def get_version():
    return {"version": "1.0.0", "log_level": settings.log_level, "timestamp": time.time()}


socket_app = socketio.ASGIApp(sio, other_asgi_app=app, socketio_path="/socket.io")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(socket_app, host="0.0.0.0", port=8000, log_level=settings.log_level.lower())
