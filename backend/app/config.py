from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False, extra="ignore")

    database_url: str = "postgresql+psycopg://ghostwater:ghostwater_dev@localhost:5432/ghostwater"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    jwt_secret: str = "change_me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 480
    refresh_token_expire_days: int = 30

    twilio_account_sid: str = "PLACEHOLDER_TWILIO_SID"
    twilio_auth_token: str = "PLACEHOLDER_TWILIO_TOKEN"
    twilio_whatsapp_from: str = "whatsapp:+14155238886"

    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    model_dir: str = "./models"
    log_level: str = "INFO"

    default_expected_pressure_bar: float = 3.5
    base_loss_lpd: int = 1000
    water_cost_per_liter: float = 5.0

    max_upload_mb: int = 100
    morning_peak_hours: tuple[int, ...] = (6, 7, 8, 9)
    zscore_threshold: float = 3.0
    ewma_alpha: float = 0.15
    classification_confidence_threshold: float = 0.65
    classification_unknown_threshold: float = 0.70

    rate_limit_default: str = "100/minute"
    login_rate_limit: str = "5/5minutes"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
