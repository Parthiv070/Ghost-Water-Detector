from redis import Redis
from ..config import settings
import logging

logger = logging.getLogger(__name__)

_redis: Redis | None = None


def get_redis() -> Redis | None:
    global _redis
    if _redis is None:
        try:
            _redis = Redis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=2)
            # Test the connection
            _redis.ping()
        except Exception as e:
            logger.warning(f"Could not connect to Redis at {settings.redis_url}: {e}")
            logger.warning("Redis features disabled. Running in degraded mode.")
            _redis = None
    return _redis
