import json
from typing import Any
import socketio
from ..config import settings
from ..utils.logger import get_logger

logger = get_logger(__name__)

sio: socketio.AsyncServer = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins=settings.cors_origins_list or "*",
    logger=False,
    engineio_logger=False,
)


@sio.event
async def connect(sid, environ, auth):
    logger.info("ws connect sid=%s", sid)


@sio.event
async def disconnect(sid):
    logger.info("ws disconnect sid=%s", sid)


async def broadcast(event: str, data: dict[str, Any]) -> None:
    try:
        await sio.emit(event, json.loads(json.dumps(data, default=str)))
    except Exception as e:
        logger.warning("ws broadcast failed: %s", e)


def broadcast_sync(event: str, data: dict[str, Any]) -> None:
    try:
        payload = json.loads(json.dumps(data, default=str))
        import asyncio
        loop = None
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            pass
        if loop and loop.is_running():
            asyncio.ensure_future(sio.emit(event, payload))
        else:
            asyncio.run(sio.emit(event, payload))
    except Exception as e:
        logger.warning("ws broadcast_sync failed: %s", e)
