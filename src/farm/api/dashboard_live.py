"""WebSocket feed for dashboard widgets.

A single dashboard socket carries topic-based data for every dashboard widget.
Clients send the complete set of topics they want; the server sends initial
state for newly added topics and pushes updates until the client unsubscribes
or disconnects.
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect
from sqlmodel import Session, select

import live_node_cache
from database import engine
from shared import (
    Crop,
    CropPublic,
    Environment,
    EnvironmentPublic,
    EnvironmentStageSchedulePublic,
    Node,
    NodePublic,
    Plant,
    PlantPublic,
)

logger = logging.getLogger(__name__)

WATCH_INTERVAL_SECONDS = 1.0
NODES_WATCH_INTERVAL_SECONDS = 3.0
SCHEDULE_PREFIX = "schedule:"

STATIC_TOPICS = {
    "environments",
    "plants",
    "crops",
    "nodes",
    "snapshots",
    "plant-snapshots",
    "system-status",
    "can-summary",
    "can-frames",
    "can-node-stats",
}
WATCHED_TOPICS = {"nodes", "system-status", "can-summary", "can-node-stats"}


@dataclass
class _Connection:
    websocket: WebSocket
    topics: set[str] = field(default_factory=set)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


_connections: dict[WebSocket, _Connection] = {}
_event_loop: asyncio.AbstractEventLoop | None = None
_watcher_task: asyncio.Task[None] | None = None


def set_event_loop(loop: asyncio.AbstractEventLoop) -> None:
    global _event_loop
    _event_loop = loop


def normalize_topics(raw: Any) -> set[str]:
    if not isinstance(raw, list):
        return set()
    topics: set[str] = set()
    for item in raw:
        if not isinstance(item, str):
            continue
        if item in STATIC_TOPICS:
            topics.add(item)
        elif item.startswith(SCHEDULE_PREFIX):
            suffix = item[len(SCHEDULE_PREFIX):]
            if suffix.isdigit():
                topics.add(item)
    return topics


def _public_dump(row: Any, model: type) -> dict[str, Any]:
    return model.model_validate(
        row.model_dump(include=set(model.model_fields))
    ).model_dump()


def _load_schedule(session: Session, environment_id: int) -> dict[str, Any] | None:
    from routers.environment_router import build_environment_schedule

    schedule: EnvironmentStageSchedulePublic | None = build_environment_schedule(
        session, environment_id
    )
    return schedule.model_dump() if schedule is not None else None


def _load_topic_sync(topic: str) -> Any:
    if topic == "snapshots":
        from routers import live_router

        return [
            live_router.latest_environment_snapshots[key].model_dump()
            for key in sorted(live_router.latest_environment_snapshots)
        ]
    if topic == "plant-snapshots":
        from routers import live_router

        return [
            live_router.latest_plant_snapshots[key].model_dump()
            for key in sorted(live_router.latest_plant_snapshots)
        ]
    if topic == "system-status":
        from routers import system_router

        return system_router._current_status().model_dump()
    if topic == "can-summary":
        from routers import live_router

        return live_router.get_can_bus_summary().model_dump()
    if topic == "can-node-stats":
        from routers import live_router

        return [
            stats.model_dump() for stats in live_router.get_can_node_stats()
        ]
    if topic == "can-frames":
        from routers import live_router

        return [frame.model_dump() for frame in live_router.can_frame_buffer]

    with Session(engine) as session:
        if topic == "environments":
            rows = session.exec(
                select(Environment)
                .where(Environment.is_active == True)  # noqa: E712
                .order_by(Environment.id)
            ).all()
            return [_public_dump(row, EnvironmentPublic) for row in rows]
        if topic == "plants":
            rows = session.exec(
                select(Plant)
                .where(Plant.is_active == True)  # noqa: E712
                .order_by(Plant.id)
            ).all()
            return [_public_dump(row, PlantPublic) for row in rows]
        if topic == "crops":
            rows = session.exec(
                select(Crop)
                .where(Crop.is_active == True)  # noqa: E712
                .order_by(Crop.id)
            ).all()
            return [_public_dump(row, CropPublic) for row in rows]
        if topic == "nodes":
            rows = session.exec(
                select(Node)
                .where(Node.is_active == True)  # noqa: E712
                .order_by(Node.id)
            ).all()
            return [
                live_node_cache.apply(_public_dump(row, NodePublic))
                for row in rows
            ]
        if topic.startswith(SCHEDULE_PREFIX):
            return _load_schedule(session, int(topic[len(SCHEDULE_PREFIX):]))
    return None


def _has_topic_subscriber(topic: str) -> bool:
    return any(topic in conn.topics for conn in _connections.values())


def _has_watched_subscriber() -> bool:
    return any(
        conn.topics & WATCHED_TOPICS for conn in _connections.values()
    )


async def _send(conn: _Connection, message: dict[str, Any]) -> None:
    async with conn.lock:
        await conn.websocket.send_json(message)


async def _drop(conn: _Connection) -> None:
    _connections.pop(conn.websocket, None)
    try:
        await conn.websocket.close()
    except Exception:
        pass


async def _send_initial(conn: _Connection, topic: str) -> None:
    try:
        data = await asyncio.to_thread(_load_topic_sync, topic)
    except Exception:
        logger.warning("Failed to load dashboard topic %s", topic, exc_info=True)
        return
    try:
        await _send(
            conn,
            {"type": "topic", "topic": topic, "data": data, "initial": True},
        )
    except Exception:
        logger.warning("Failed to send dashboard topic %s", topic, exc_info=True)
        _connections.pop(conn.websocket, None)


async def _broadcast(topic: str, data: Any) -> None:
    connections = [
        conn for conn in list(_connections.values()) if topic in conn.topics
    ]
    for conn in connections:
        try:
            await _send(
                conn,
                {"type": "topic", "topic": topic, "data": data, "initial": False},
            )
        except Exception:
            logger.info("Dropping dashboard socket after send failure")
            _connections.pop(conn.websocket, None)
            try:
                await conn.websocket.close()
            except Exception:
                pass


async def publish_snapshots() -> None:
    if not _has_topic_subscriber("snapshots"):
        return
    try:
        data = await asyncio.to_thread(_load_topic_sync, "snapshots")
        await _broadcast("snapshots", data)
    except Exception:
        logger.warning("Failed to publish dashboard snapshots", exc_info=True)


async def publish_plant_snapshots() -> None:
    if not _has_topic_subscriber("plant-snapshots"):
        return
    try:
        data = await asyncio.to_thread(_load_topic_sync, "plant-snapshots")
        await _broadcast("plant-snapshots", data)
    except Exception:
        logger.warning("Failed to publish dashboard plant snapshots", exc_info=True)


async def publish_can_frames(frames: list[dict[str, Any]]) -> None:
    if not _has_topic_subscriber("can-frames"):
        return
    await _broadcast("can-frames", frames)


async def _notify_changed_async(
    topics: set[str], all_schedules: bool = False
) -> None:
    targets = set(topics)
    if all_schedules:
        for conn in list(_connections.values()):
            targets.update(
                topic for topic in conn.topics if topic.startswith(SCHEDULE_PREFIX)
            )
    for topic in sorted(targets):
        if not _has_topic_subscriber(topic):
            continue
        try:
            data = await asyncio.to_thread(_load_topic_sync, topic)
            await _broadcast(topic, data)
        except Exception:
            logger.warning("Failed to publish dashboard topic %s", topic, exc_info=True)


async def publish_topics(
    topics: set[str], *, all_schedules: bool = False
) -> None:
    await _notify_changed_async(topics, all_schedules=all_schedules)


def notify_topics_changed(
    topics: set[str] | None = None, *, all_schedules: bool = False
) -> None:
    """Schedule a topic refresh from synchronous router handlers."""
    loop = _event_loop
    if loop is None or loop.is_closed():
        return
    asyncio.run_coroutine_threadsafe(
        _notify_changed_async(set(topics or ()), all_schedules=all_schedules),
        loop,
    )


async def _watch_loop() -> None:
    last_nodes: str | None = None
    last_status: str | None = None
    next_nodes_at = 0.0
    try:
        while _has_watched_subscriber():
            await asyncio.sleep(WATCH_INTERVAL_SECONDS)
            if not _has_watched_subscriber():
                break

            if _has_topic_subscriber("system-status"):
                try:
                    data = await asyncio.to_thread(
                        _load_topic_sync, "system-status"
                    )
                    encoded = json.dumps(data, sort_keys=True)
                    if encoded != last_status:
                        last_status = encoded
                        await _broadcast("system-status", data)
                except Exception:
                    logger.warning(
                        "Failed to watch system status", exc_info=True
                    )

            now = time.monotonic()
            if _has_topic_subscriber("nodes") and now >= next_nodes_at:
                try:
                    data = await asyncio.to_thread(_load_topic_sync, "nodes")
                    encoded = json.dumps(data, sort_keys=True)
                    if encoded != last_nodes:
                        last_nodes = encoded
                        await _broadcast("nodes", data)
                except Exception:
                    logger.warning("Failed to watch nodes", exc_info=True)
                next_nodes_at = now + NODES_WATCH_INTERVAL_SECONDS

            if _has_topic_subscriber("can-summary"):
                try:
                    data = await asyncio.to_thread(
                        _load_topic_sync, "can-summary"
                    )
                    await _broadcast("can-summary", data)
                except Exception:
                    logger.warning(
                        "Failed to watch CAN summary", exc_info=True
                    )

            if _has_topic_subscriber("can-node-stats"):
                try:
                    data = await asyncio.to_thread(
                        _load_topic_sync, "can-node-stats"
                    )
                    await _broadcast("can-node-stats", data)
                except Exception:
                    logger.warning(
                        "Failed to watch CAN node stats", exc_info=True
                    )
    finally:
        pass


def _watcher_done(task: asyncio.Task[None]) -> None:
    global _watcher_task
    if _watcher_task is task:
        _watcher_task = None


async def _sync_watcher() -> None:
    global _watcher_task
    if _has_watched_subscriber():
        if _watcher_task is None or _watcher_task.done():
            _watcher_task = asyncio.create_task(_watch_loop())
            _watcher_task.add_done_callback(_watcher_done)
    elif _watcher_task is not None and not _watcher_task.done():
        _watcher_task.cancel()
        try:
            await _watcher_task
        except asyncio.CancelledError:
            pass
        _watcher_task = None


async def handle_dashboard_ws(websocket: WebSocket) -> None:
    global _event_loop
    _event_loop = asyncio.get_running_loop()
    await websocket.accept()
    conn = _Connection(websocket=websocket)
    _connections[websocket] = conn
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                message = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(message, dict):
                continue
            message_type = message.get("type")
            if message_type == "set_topics":
                next_topics = normalize_topics(message.get("topics"))
                added = next_topics - conn.topics
                conn.topics = next_topics
                for topic in sorted(added):
                    await _send_initial(conn, topic)
                await _sync_watcher()
            elif message_type == "refresh":
                topics = normalize_topics(message.get("topics")) & conn.topics
                for topic in sorted(topics):
                    await _send_initial(conn, topic)
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.warning("Dashboard socket error", exc_info=True)
    finally:
        _connections.pop(websocket, None)
        await _sync_watcher()
