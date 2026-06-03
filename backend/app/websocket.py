import json
import redis as sync_redis
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.config import settings
import structlog

log = structlog.get_logger()
router = APIRouter()

_connections: set[WebSocket] = set()

REDIS_CHANNEL = "reachforge:broadcast"


async def broadcast(event: dict):
    """Push event to all connected WebSocket clients (in-process)."""
    dead = set()
    for ws in _connections:
        try:
            await ws.send_text(json.dumps(event))
        except Exception:
            dead.add(ws)
    _connections.difference_update(dead)


def broadcast_from_worker(event: dict):
    """Called from Celery workers — publishes to Redis channel so FastAPI relays it."""
    try:
        r = sync_redis.from_url(settings.redis_url, decode_responses=True)
        r.publish(REDIS_CHANNEL, json.dumps(event))
    except Exception as e:
        log.warning("Worker broadcast failed", error=str(e))


@router.websocket("/ws/inbox")
async def inbox_ws(websocket: WebSocket):
    await websocket.accept()
    _connections.add(websocket)
    log.info("WebSocket connected", total=len(_connections))
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        _connections.discard(websocket)
        log.info("WebSocket disconnected", total=len(_connections))
