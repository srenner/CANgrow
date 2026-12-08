from sqlmodel import Field, SQLModel

from shared.defaults import (
    DEFAULT_HUMIDITY_TOLERANCE,
    DEFAULT_TARGET_HUMIDITY,
    DEFAULT_TARGET_TEMPERATURE,
    DEFAULT_TEMPERATURE_TOLERANCE,
)
from shared.models.base_table import BaseTable


LIGHT_KIND = "light"
TEMPERATURE_KIND = "temperature"
HUMIDITY_KIND = "humidity"
SCHEDULE_KINDS = (LIGHT_KIND, TEMPERATURE_KIND, HUMIDITY_KIND)


class EnvironmentTarget(BaseTable, table=True):
    """
    A band inside the repeating weekly schedule.

    ``day`` is 0 for Monday through 6 for Sunday. A band covers local time from
    ``start_minute`` (inclusive) to ``end_minute`` (exclusive), measured from
    midnight. Bands never cross midnight; split them into two rows instead.

    ``kind`` selects what the band controls. ``light`` bands switch lights on
    while present and use ``value=1.0``. ``temperature`` and ``humidity`` bands
    override the profile target for their time range.
    """

    id: int | None = Field(default=None, primary_key=True)
    environment_profile_id: int = Field(foreign_key="environmentprofile.id")
    day: int
    start_minute: int
    end_minute: int
    kind: str
    value: float
    tolerance: float | None = Field(default=None)


class EnvironmentTargetPublic(SQLModel):
    """Schema for GET response"""

    id: int
    created_at: int
    updated_at: int
    is_active: bool
    environment_profile_id: int
    day: int
    start_minute: int
    end_minute: int
    kind: str
    value: float
    tolerance: float | None = Field(default=None)


class ScheduleTargets(SQLModel):
    """Profile-level targets used when no band covers the current moment."""

    target_temperature: float | None = Field(default=DEFAULT_TARGET_TEMPERATURE)
    temperature_tolerance: float | None = Field(default=DEFAULT_TEMPERATURE_TOLERANCE)
    target_humidity: float | None = Field(default=DEFAULT_TARGET_HUMIDITY)
    humidity_tolerance: float | None = Field(default=DEFAULT_HUMIDITY_TOLERANCE)


class ScheduleBandInput(SQLModel):
    """A band supplied when replacing a profile's schedule."""

    day: int
    start_minute: int
    end_minute: int
    kind: str
    value: float
    tolerance: float | None = Field(default=None)


class EnvironmentScheduleUpdate(SQLModel):
    """Replace a profile's weekly schedule in one request."""

    targets: ScheduleTargets
    bands: list[ScheduleBandInput]


class ActiveTargets(SQLModel):
    """Targets that apply at the moment the schedule was read."""

    day: int
    minute: int
    light_status: bool
    target_temperature: float | None = Field(default=None)
    temperature_tolerance: float | None = Field(default=None)
    target_humidity: float | None = Field(default=None)
    humidity_tolerance: float | None = Field(default=None)


class EnvironmentSchedulePublic(SQLModel):
    """A profile's full weekly schedule plus the currently active targets."""

    environment_profile_id: int
    targets: ScheduleTargets
    bands: list[EnvironmentTargetPublic]
    active: ActiveTargets
