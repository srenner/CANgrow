"""Help for resolving and validating repeating weekly light/target bands."""

from __future__ import annotations

from datetime import datetime
from typing import Iterable, Protocol

from shared.models.environment_target import (
    HUMIDITY_KIND,
    LIGHT_KIND,
    SCHEDULE_KINDS,
    TEMPERATURE_KIND,
)

MINUTES_PER_DAY = 24 * 60
DAYS_PER_WEEK = 7


class TargetBand(Protocol):
    day: int
    start_minute: int
    end_minute: int
    kind: str
    value: float
    tolerance: float | None


class TargetBase(Protocol):
    target_temperature: float | None
    temperature_tolerance: float | None
    target_humidity: float | None
    humidity_tolerance: float | None


def validate_bands(bands: Iterable[TargetBand]) -> list[str]:
    """Return human-readable problems with a set of bands; empty means valid."""
    errors: list[str] = []
    by_day_kind: dict[tuple[int, str], list[TargetBand]] = {}

    for band in bands:
        if band.day < 0 or band.day >= DAYS_PER_WEEK:
            errors.append(f"day must be 0-6, got {band.day}")
        if band.start_minute < 0 or band.end_minute > MINUTES_PER_DAY:
            errors.append("band times must stay within one day")
        elif band.start_minute >= band.end_minute:
            errors.append("band must end after it starts")
        if band.kind not in SCHEDULE_KINDS:
            errors.append(f"unknown band kind {band.kind!r}")
        if band.tolerance is not None and band.tolerance < 0:
            errors.append("tolerance cannot be negative")
        if band.kind == LIGHT_KIND and band.value <= 0:
            errors.append("light bands must have a positive value")
        if band.kind == HUMIDITY_KIND and not 0 <= band.value <= 100:
            errors.append("humidity must be between 0 and 100")
        by_day_kind.setdefault((band.day, band.kind), []).append(band)

    for (day, kind), group in by_day_kind.items():
        ordered = sorted(group, key=lambda band: band.start_minute)
        for previous, current in zip(ordered, ordered[1:]):
            if current.start_minute < previous.end_minute:
                errors.append(
                    f"{kind} bands overlap on day {day}: "
                    f"{previous.start_minute}-{previous.end_minute} and "
                    f"{current.start_minute}-{current.end_minute}"
                )

    return errors


def _covering_band(
    bands: Iterable[TargetBand], day: int, minute: int, kind: str
) -> TargetBand | None:
    for band in bands:
        if band.day == day and band.kind == kind:
            if band.start_minute <= minute < band.end_minute:
                return band
    return None


def active_targets(
    bands: Iterable[TargetBand],
    stage: TargetBase,
    now: datetime | None = None,
) -> dict[str, object]:
    """Resolve the targets that apply at *now* in the server's local time."""
    moment = now or datetime.now()
    bands = list(bands)
    day = moment.weekday()
    minute = moment.hour * 60 + moment.minute

    light_band = _covering_band(bands, day, minute, LIGHT_KIND)
    temperature_band = _covering_band(bands, day, minute, TEMPERATURE_KIND)
    humidity_band = _covering_band(bands, day, minute, HUMIDITY_KIND)

    temperature_tolerance = stage.temperature_tolerance
    if temperature_band is not None and temperature_band.tolerance is not None:
        temperature_tolerance = temperature_band.tolerance

    humidity_tolerance = stage.humidity_tolerance
    if humidity_band is not None and humidity_band.tolerance is not None:
        humidity_tolerance = humidity_band.tolerance

    return {
        "day": day,
        "minute": minute,
        "light_status": light_band is not None,
        "target_temperature": (
            temperature_band.value
            if temperature_band is not None
            else stage.target_temperature
        ),
        "temperature_tolerance": temperature_tolerance,
        "target_humidity": (
            humidity_band.value
            if humidity_band is not None
            else stage.target_humidity
        ),
        "humidity_tolerance": humidity_tolerance,
    }
