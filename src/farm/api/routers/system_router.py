import logging
import os
import threading
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import APIRouter

import dashboard_live
from shared.models.system_defaults import SystemDefaultsPublic
from shared.models.system_status import ServiceHeartbeat, SystemStatusPublic
from shared.models.system_time import SystemTimePublic
from shared.service_status import HEARTBEAT_TIMEOUT_MS

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/system", tags=["system"])

_heartbeat_lock = threading.Lock()
_last_heartbeat: ServiceHeartbeat | None = None
_last_heartbeat_at_ms: int | None = None


def _current_status() -> SystemStatusPublic:
    with _heartbeat_lock:
        heartbeat = _last_heartbeat
        heartbeat_at_ms = _last_heartbeat_at_ms
    if heartbeat is None or heartbeat_at_ms is None:
        return SystemStatusPublic()
    fresh = int(time.time() * 1000) - heartbeat_at_ms <= HEARTBEAT_TIMEOUT_MS
    online = (
        fresh
        and (heartbeat.mode == "http" or heartbeat.mqtt_connected is True)
        and heartbeat.can_connected is not False
    )
    return SystemStatusPublic(
        mode=heartbeat.mode,
        online=online,
        mqtt_connected=heartbeat.mqtt_connected,
        can_connected=heartbeat.can_connected,
        last_seen_at=heartbeat_at_ms,
    )


def _system_timezone_name() -> str | None:
    """Best-effort IANA name for the farm's system timezone."""
    candidates: list[str] = []

    tz_env = os.environ.get("TZ")
    if tz_env:
        candidates.append(tz_env)

    try:
        candidates.append(Path("/etc/timezone").read_text(encoding="utf-8").strip())
    except OSError:
        pass

    try:
        localtime = Path("/etc/localtime").resolve()
        zoneinfo_root = Path("/usr/share/zoneinfo")
        if localtime.is_relative_to(zoneinfo_root):
            candidates.append(str(localtime.relative_to(zoneinfo_root)))
    except OSError:
        pass

    for candidate in candidates:
        if not candidate:
            continue
        try:
            ZoneInfo(candidate)
            return candidate
        except Exception:
            continue

    return None


@router.get(
    "/status",
    response_model=SystemStatusPublic,
    operation_id="getSystemStatus",
)
def get_system_status() -> SystemStatusPublic:
    return _current_status()


@router.post(
    "/heartbeat",
    response_model=SystemStatusPublic,
    operation_id="postSystemHeartbeat",
)
def post_system_heartbeat(heartbeat: ServiceHeartbeat) -> SystemStatusPublic:
    global _last_heartbeat, _last_heartbeat_at_ms
    with _heartbeat_lock:
        _last_heartbeat = heartbeat
        _last_heartbeat_at_ms = int(time.time() * 1000)
    dashboard_live.notify_topics_changed({"system-status"})
    return _current_status()


@router.get(
    "/defaults",
    response_model=SystemDefaultsPublic,
    operation_id="getSystemDefaults",
)
def get_system_defaults() -> SystemDefaultsPublic:
    return SystemDefaultsPublic()


@router.get(
    "/time",
    response_model=SystemTimePublic,
    operation_id="getSystemTime",
)
def get_system_time() -> SystemTimePublic:
    offset = datetime.now().astimezone().utcoffset()
    return SystemTimePublic(
        now=int(time.time() * 1000),
        timezone=_system_timezone_name(),
        utc_offset_minutes=int(offset.total_seconds() // 60) if offset else 0,
    )
