import logging
import os
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import APIRouter

from shared.models.system_defaults import SystemDefaultsPublic
from shared.models.system_time import SystemTimePublic

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/system", tags=["system"])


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
