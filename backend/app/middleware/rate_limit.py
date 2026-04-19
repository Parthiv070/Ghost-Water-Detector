from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from ..config import settings


def _key_func(request: Request) -> str:
    return get_remote_address(request)


limiter = Limiter(key_func=_key_func, default_limits=[settings.rate_limit_default])


RateLimitMiddleware = SlowAPIMiddleware


def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={"detail": f"Rate limit exceeded: {exc.detail}"},
    )
