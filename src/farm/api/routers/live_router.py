import asyncio
import logging
from typing import List
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from sqlalchemy import create_engine
from sqlmodel import Session
from shared.config import Settings
from shared.live_cache import LiveCache
from shared.models.environment_history import EnvironmentHistory, EnvironmentHistoryCreate, EnvironmentHistoryPublic

logger = logging.getLogger(__name__)

environment_history_cache = LiveCache[EnvironmentHistory](
    timestamp_attr=EnvironmentHistory.datetime.key, 
    group_id_attr=EnvironmentHistory.environment_id.key, 
    time_window_minutes=15)

ws_connections: dict[int, set[WebSocket]] = {}
_environment_broadcast_locks: dict[int, asyncio.Lock] = {}


def _get_environment_broadcast_lock(environment_id: int) -> asyncio.Lock:
    """Gets the lock used to send broadcasts to one environment at a time."""
    return _environment_broadcast_locks.setdefault(environment_id, asyncio.Lock())

settings = Settings()
engine = create_engine(settings.DATABASE_URL, echo=True, connect_args=settings.CONNECT_ARGS)

def get_session():
    with Session(engine) as session:
        yield session

router = APIRouter(
    prefix="/live",
    tags=["live"]
)

@router.get("/environment-history", response_model=List[dict])
def get_live_environment_history():
    return jsonable_encoder(environment_history_cache.items)

@router.get("/environment-history/{environmentId}", response_model=List[EnvironmentHistoryPublic])
def get_live_environment_history_by_group(environmentId: int):
        try:
            return jsonable_encoder(environment_history_cache.get_group(environmentId))
        except Exception as exc:
            logger.error(f"Error fetching environment history for environment {environmentId}: {exc}", exc_info=True)
            raise HTTPException(status_code=500, detail="Unable to fetch live environment history")

@router.websocket("/ws/environment-history/{environmentId}")
async def environment_history_ws(websocket: WebSocket, environmentId: int):
    await websocket.accept()
    connections = ws_connections.setdefault(environmentId, set())
    connections.add(websocket)
    logger.info("Live socket connected for environment %s (%d open)", environmentId, len(connections))
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        connections.discard(websocket)
        if not connections:
            ws_connections.pop(environmentId, None)
            _environment_broadcast_locks.pop(environmentId, None)
        logger.info("Live socket closed for environment %s (%d open)", environmentId, len(connections))

@router.post("/environment-history", response_model=int, operation_id="createLiveEnvironmentHistory")
async def post_live_environment_history(*, environment_history: EnvironmentHistoryCreate):
    validated_environment_history = EnvironmentHistory.model_validate(environment_history)
    environment_history_cache.add(validated_environment_history)

    environment_id = validated_environment_history.environment_id
    payload = validated_environment_history.model_dump()

    if environment_id is not None:
        connections = ws_connections.get(environment_id)
        if connections:
            stale: list[WebSocket] = []
            async with _get_environment_broadcast_lock(environment_id):
                for connection in list(connections):
                    try:
                        await connection.send_json(payload)
                    except Exception:
                        logger.warning("Dropping live socket for environment %s", environment_id, exc_info=True)
                        stale.append(connection)
                for connection in stale:
                    connections.discard(connection)
                if not connections:
                    ws_connections.pop(environment_id, None)
                    _environment_broadcast_locks.pop(environment_id, None)

    return len(environment_history_cache.items)