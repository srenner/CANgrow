from sqlmodel import Field, SQLModel

from shared.defaults import (
    DEFAULT_HUMIDITY_TOLERANCE,
    DEFAULT_TARGET_HUMIDITY,
    DEFAULT_TARGET_TEMPERATURE,
    DEFAULT_TEMPERATURE_TOLERANCE,
)


LIGHT_KIND = "light"
TEMPERATURE_KIND = "temperature"
HUMIDITY_KIND = "humidity"
SCHEDULE_KINDS = (LIGHT_KIND, TEMPERATURE_KIND, HUMIDITY_KIND)


class ScheduleTargets(SQLModel):
    """Stage-level targets used when no band covers the current moment."""

    target_temperature: float | None = Field(default=DEFAULT_TARGET_TEMPERATURE)
    temperature_tolerance: float | None = Field(default=DEFAULT_TEMPERATURE_TOLERANCE)
    target_humidity: float | None = Field(default=DEFAULT_TARGET_HUMIDITY)
    humidity_tolerance: float | None = Field(default=DEFAULT_HUMIDITY_TOLERANCE)


class ScheduleBandInput(SQLModel):
    """A band supplied when replacing a stage's schedule."""

    day: int
    start_minute: int
    end_minute: int
    kind: str
    value: float
    tolerance: float | None = Field(default=None)


class ActiveTargets(SQLModel):
    """Targets that apply at the moment the schedule was read."""

    day: int
    minute: int
    light_status: bool
    target_temperature: float | None = Field(default=None)
    temperature_tolerance: float | None = Field(default=None)
    target_humidity: float | None = Field(default=None)
    humidity_tolerance: float | None = Field(default=None)
