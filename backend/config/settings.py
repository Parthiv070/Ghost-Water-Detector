"""
Backend configuration and settings management
"""
from pydantic import Field
from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # App
    APP_NAME: str = "Ghost Water Detector"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    
    # Server
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    
    # Security
    SECRET_KEY: str = "dev-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # Database
    DATABASE_URL: str = "sqlite:///./ghost_water_detector.db"
    
    # CORS
    CORS_ORIGINS: list = Field(default=[
        "http://localhost:3000",
        "http://localhost:8000",
        "https://localhost:3000",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:8000",
    ])
    
    # Twilio
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_WHATSAPP_FROM: str = ""
    
    # ML Model paths
    ML_MODEL_PATH: str = "./ml_model/model_artifacts/classifier_rf.pkl"
    ML_BASELINE_PATH: str = "./ml_model/model_artifacts/baseline.pkl"
    
    class Config:
        # Don't load from .env to avoid parsing issues with pydantic-settings
        env_file = None
        extra = "allow"

@lru_cache()
def get_settings():
    """Get cached settings instance"""
    return Settings()
