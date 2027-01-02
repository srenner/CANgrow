import asyncio
import logging
import time
from collections import deque
from typing import List
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
import dashboard_live
import live_node_cache
from database import get_session  # noqa: F401  shared session dependency for future persistence
from shared.live_cache import LiveCache
from shared.models.node import NodeLiveState
from shared.models.can_frame import (
    CanBusSummary,
    CanFrameMessage,
    CanNodeStats,
    CanNodeStatsReport,
)
from shared.models.environment_history import (
    EnvironmentHistory,
    EnvironmentHistoryCreate,
    EnvironmentHistoryPublic,
    EnvironmentSnapshot,
)
from shared.models.plant_history import PlantLiveReading
from shared.models.reading import PlantReadingMessage, ReadingMessage
from shared.soil_moisture import moisture_percent

logger = logging.getLogger(__name__)

environment_history_cache = LiveCache[EnvironmentHistory](
    timestamp_attr=EnvironmentHistory.datetime.key, 
    group_id_attr=EnvironmentHistory.environment_id.key, 
    time_window_minutes=15)

latest_environment_snapshots: dict[int, EnvironmentSnapshot] = {}

plant_history_cache = LiveCache[PlantLiveReading](
    timestamp_attr="datetime",
    group_id_attr="plant_id",
    time_window_minutes=15,
)
latest_plant_snapshots: dict[int, PlantLiveReading] = {}

ws_connections: dict[int, set[WebSocket]] = {}
_environment_broadcast_locks: dict[int, asyncio.Lock] = {}
plant_ws_connections: dict[int, set[WebSocket]] = {}
_plant_broadcast_locks: dict[int, asyncio.Lock] = {}

CAN_FRAME_BUFFER_SIZE = 1024
CAN_RATE_WINDOW_SECONDS = 5.0
CAN_RATE_SAMPLE_LIMIT = 5000
can_frame_buffer: deque[CanFrameMessage] = deque(maxlen=CAN_FRAME_BUFFER_SIZE)
can_frame_arrivals: deque[float] = deque(maxlen=CAN_RATE_SAMPLE_LIMIT)
_last_can_frame_at: float | None = None
CAN_NODE_STATS_STALE_SECONDS = 10.0
can_node_stats: dict[int, tuple[CanNodeStatsReport, float]] = {}
ws_can_connections: set[WebSocket] = set()
_can_broadcast_lock = asyncio.Lock()


def _get_environment_broadcast_lock(environment_id: int) -> asyncio.Lock:
    """Gets the lock used to send broadcasts to one environment at a time."""
    return _environment_broadcast_locks.setdefault(environment_id, asyncio.Lock())


def _get_plant_broadcast_lock(plant_id: int) -> asyncio.Lock:
    """Gets the lock used to send broadcasts to one plant at a time."""
    return _plant_broadcast_locks.setdefault(plant_id, asyncio.Lock())

router = APIRouter(
    prefix="/live",
    tags=["live"]
)

@router.get("/environment-history", response_model=List[EnvironmentHistoryPublic])
def get_live_environment_history():
    return jsonable_encoder(environment_history_cache.items)

@router.get("/environment-snapshots", response_model=List[EnvironmentSnapshot], operation_id="getLiveEnvironmentSnapshots")
def get_live_environment_snapshots():
    return [latest_environment_snapshots[key] for key in sorted(latest_environment_snapshots)]


@router.get(
    "/plant-snapshots",
    response_model=List[PlantLiveReading],
    operation_id="getLivePlantSnapshots",
)
def get_live_plant_snapshots():
    return [latest_plant_snapshots[key] for key in sorted(latest_plant_snapshots)]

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


@router.get(
    "/plant-history/{plantId}",
    response_model=List[PlantLiveReading],
    operation_id="getLivePlantHistoryByPlant",
)
def get_live_plant_history_by_plant(plantId: int):
    return jsonable_encoder(plant_history_cache.get_group(plantId))


@router.websocket("/ws/plant-history/{plantId}")
async def plant_history_ws(websocket: WebSocket, plantId: int):
    await websocket.accept()
    connections = plant_ws_connections.setdefault(plantId, set())
    connections.add(websocket)
    logger.info("Live socket connected for plant %s (%d open)", plantId, len(connections))
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        connections.discard(websocket)
        if not connections:
            plant_ws_connections.pop(plantId, None)
            _plant_broadcast_locks.pop(plantId, None)
        logger.info("Live socket closed for plant %s (%d open)", plantId, len(connections))


async def ingest_plant(reading: PlantReadingMessage) -> None:
    """Feed one plant soil reading from MQTT through the live path."""
    await _ingest_plant_entry(
        PlantLiveReading(
            plant_id=reading.plant_id,
            soil_moisture=reading.soil_moisture,
            soil_moisture_percent=moisture_percent(reading.soil_moisture),
            soil_temperature=reading.soil_temperature,
            sensor_fault=reading.sensor_fault,
            flow_stalled=reading.flow_stalled,
            datetime=reading.at,
        )
    )


async def _ingest_plant_entry(reading: PlantLiveReading) -> None:
    plant_history_cache.add(reading)
    latest_plant_snapshots[reading.plant_id] = reading
    payload = reading.model_dump()
    plant_id = reading.plant_id
    connections = plant_ws_connections.get(plant_id)
    if connections:
        stale: list[WebSocket] = []
        async with _get_plant_broadcast_lock(plant_id):
            for connection in list(connections):
                try:
                    await connection.send_json(payload)
                except Exception:
                    logger.warning(
                        "Dropping live plant socket for plant %s", plant_id, exc_info=True
                    )
                    stale.append(connection)
            for connection in stale:
                connections.discard(connection)
            if not connections:
                plant_ws_connections.pop(plant_id, None)
                _plant_broadcast_locks.pop(plant_id, None)
    await dashboard_live.publish_plant_snapshots()


@router.post("/plant-history", response_model=int, operation_id="createLivePlantHistory")
async def post_live_plant_history(*, plant_reading: PlantReadingMessage):
    await ingest_plant(plant_reading)
    return len(plant_history_cache.items)

async def ingest(reading: ReadingMessage) -> None:
    """Feed one MQTT reading through the same path as the HTTP endpoint."""
    await _ingest_entry(
        EnvironmentHistory(
            environment_id=reading.environment_id,
            light_status=reading.light_status,
            heat_status=reading.heat_status,
            temperature=reading.temperature,
            humidity=reading.humidity,
            gas=reading.gas,
            datetime=reading.at,
        )
    )


async def _ingest_entry(validated_environment_history: EnvironmentHistory) -> None:
    environment_history_cache.add(validated_environment_history)

    environment_id = validated_environment_history.environment_id
    payload = validated_environment_history.model_dump()

    if environment_id is not None:
        latest_environment_snapshots[environment_id] = EnvironmentSnapshot(
            environment_id=environment_id,
            light_status=validated_environment_history.light_status,
            heat_status=validated_environment_history.heat_status,
            temperature=validated_environment_history.temperature,
            humidity=validated_environment_history.humidity,
            datetime=validated_environment_history.datetime,
        )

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
        await dashboard_live.publish_snapshots()


@router.post("/environment-history", response_model=int, operation_id="createLiveEnvironmentHistory")
async def post_live_environment_history(*, environment_history: EnvironmentHistoryCreate):
    await _ingest_entry(EnvironmentHistory.model_validate(environment_history))
    return len(environment_history_cache.items)


@router.post("/nodes", response_model=int, include_in_schema=False)
async def post_live_nodes(*, states: List[NodeLiveState]) -> int:
    count = live_node_cache.replace_many(states)
    await dashboard_live.publish_topics({"nodes"})
    return count


@router.post("/can-frames", response_model=int, operation_id="postLiveCanFrames")
async def post_live_can_frames(*, frames: List[CanFrameMessage]) -> int:
    global _last_can_frame_at
    if not frames:
        return len(can_frame_buffer)
    can_frame_buffer.extend(frames)
    now = time.monotonic()
    can_frame_arrivals.extend([now] * len(frames))
    _last_can_frame_at = now
    payload = [frame.model_dump() for frame in frames]
    async with _can_broadcast_lock:
        stale: list[WebSocket] = []
        for connection in list(ws_can_connections):
            try:
                await connection.send_json(payload)
            except Exception:
                stale.append(connection)
        for connection in stale:
            ws_can_connections.discard(connection)
            logger.info("Dropped CAN bus socket (%d open)", len(ws_can_connections))
    await dashboard_live.publish_can_frames(payload)
    return len(can_frame_buffer)


def get_can_bus_summary() -> CanBusSummary:
    now = time.monotonic()
    cutoff = now - CAN_RATE_WINDOW_SECONDS
    while can_frame_arrivals and can_frame_arrivals[0] < cutoff:
        can_frame_arrivals.popleft()
    last_frame = can_frame_buffer[-1] if can_frame_buffer else None
    last_frame_age_ms = (
        max(0, int((now - _last_can_frame_at) * 1000))
        if _last_can_frame_at is not None
        else None
    )
    return CanBusSummary(
        buffered_frames=len(can_frame_buffer),
        frames_per_second=round(len(can_frame_arrivals) / CAN_RATE_WINDOW_SECONDS, 1),
        last_frame=last_frame,
        last_frame_age_ms=last_frame_age_ms,
    )


@router.post(
    "/can-node-stats",
    response_model=int,
    operation_id="postLiveCanNodeStats",
)
async def post_live_can_node_stats(*, reports: List[CanNodeStatsReport]) -> int:
    received_at = time.monotonic()
    for report in reports:
        can_node_stats[report.node_record_id] = (report, received_at)
    return len(can_node_stats)


def get_can_node_stats() -> list[CanNodeStats]:
    now_monotonic = time.monotonic()
    now_ms = int(time.time() * 1000)
    result: list[CanNodeStats] = []
    for node_record_id in sorted(can_node_stats):
        report, received_at = can_node_stats[node_record_id]
        stale = now_monotonic - received_at > CAN_NODE_STATS_STALE_SECONDS
        last_frame_age_ms = (
            max(0, now_ms - report.last_frame_at)
            if report.last_frame_at is not None
            else None
        )
        result.append(
            CanNodeStats(
                **report.model_dump(
                    exclude={"frames_per_second"},
                ),
                frames_per_second=0.0 if stale else report.frames_per_second,
                last_frame_age_ms=last_frame_age_ms,
                stale=stale,
            )
        )
    return result


@router.get(
    "/can-node-stats",
    response_model=List[CanNodeStats],
    operation_id="getLiveCanNodeStats",
)
def get_live_can_node_stats() -> list[CanNodeStats]:
    return get_can_node_stats()


@router.get(
    "/can-bus/summary",
    response_model=CanBusSummary,
    operation_id="getLiveCanBusSummary",
)
async def get_live_can_bus_summary() -> CanBusSummary:
    return get_can_bus_summary()


@router.websocket("/ws/dashboard")
async def dashboard_ws(websocket: WebSocket):
    await dashboard_live.handle_dashboard_ws(websocket)


@router.websocket("/ws/can-bus")
async def can_bus_ws(websocket: WebSocket):
    await websocket.accept()
    try:
        async with _can_broadcast_lock:
            backlog = [frame.model_dump() for frame in can_frame_buffer]
            if backlog:
                await websocket.send_json(backlog)
            ws_can_connections.add(websocket)
        logger.info("CAN bus socket connected (%d open)", len(ws_can_connections))
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        ws_can_connections.discard(websocket)
        logger.info("CAN bus socket closed (%d open)", len(ws_can_connections))
