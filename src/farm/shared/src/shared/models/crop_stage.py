import time

from sqlmodel import Field, SQLModel

from shared.defaults import (
    DEFAULT_HUMIDITY_TOLERANCE,
    DEFAULT_TARGET_HUMIDITY,
    DEFAULT_TARGET_TEMPERATURE,
    DEFAULT_TEMPERATURE_TOLERANCE,
)
from shared.models.base_table import BaseTable
from shared.models.environment_target import (
    ActiveTargets,
    ScheduleBandInput,
    ScheduleTargets,
)


class CropStage(BaseTable, table=True):
    """One ordered stage of a CropType with its own targets and weekly bands."""

    id: int | None = Field(default=None, primary_key=True)
    crop_type_id: int = Field(foreign_key="croptype.id", index=True)
    name: str
    descr: str | None = Field(default="")
    sort_order: int = Field(default=0)
    duration_days: int | None = Field(default=None)
    target_temperature: float | None = Field(default=DEFAULT_TARGET_TEMPERATURE)
    temperature_tolerance: float | None = Field(default=DEFAULT_TEMPERATURE_TOLERANCE)
    target_humidity: float | None = Field(default=DEFAULT_TARGET_HUMIDITY)
    humidity_tolerance: float | None = Field(default=DEFAULT_HUMIDITY_TOLERANCE)


class CropStageCreate(SQLModel):
    """Schema for POST requests."""

    name: str
    descr: str = Field(default="")
    sort_order: int | None = Field(default=None)
    duration_days: int | None = Field(default=None)
    target_temperature: float | None = Field(default=DEFAULT_TARGET_TEMPERATURE)
    temperature_tolerance: float | None = Field(default=DEFAULT_TEMPERATURE_TOLERANCE)
    target_humidity: float | None = Field(default=DEFAULT_TARGET_HUMIDITY)
    humidity_tolerance: float | None = Field(default=DEFAULT_HUMIDITY_TOLERANCE)


class CropStagePatch(SQLModel):
    """Schema for PATCH requests."""

    name: str | None = Field(default=None)
    descr: str | None = Field(default=None)
    sort_order: int | None = Field(default=None)
    duration_days: int | None = Field(default=None)
    target_temperature: float | None = Field(default=None)
    temperature_tolerance: float | None = Field(default=None)
    target_humidity: float | None = Field(default=None)
    humidity_tolerance: float | None = Field(default=None)


class CropStagePublic(SQLModel):
    """Schema for GET responses."""

    id: int
    created_at: int
    updated_at: int
    is_active: bool
    crop_type_id: int
    name: str
    descr: str | None = Field(default="")
    sort_order: int
    duration_days: int | None = Field(default=None)
    target_temperature: float | None = Field(default=DEFAULT_TARGET_TEMPERATURE)
    temperature_tolerance: float | None = Field(default=DEFAULT_TEMPERATURE_TOLERANCE)
    target_humidity: float | None = Field(default=DEFAULT_TARGET_HUMIDITY)
    humidity_tolerance: float | None = Field(default=DEFAULT_HUMIDITY_TOLERANCE)


class CropStageBand(BaseTable, table=True):
    """A band in a stage's repeating weekly schedule."""

    id: int | None = Field(default=None, primary_key=True)
    crop_stage_id: int = Field(foreign_key="cropstage.id", index=True)
    day: int
    start_minute: int
    end_minute: int
    kind: str
    value: float
    tolerance: float | None = Field(default=None)


class CropStageBandPublic(SQLModel):
    """Schema for GET responses."""

    id: int
    created_at: int
    updated_at: int
    is_active: bool
    crop_stage_id: int
    day: int
    start_minute: int
    end_minute: int
    kind: str
    value: float
    tolerance: float | None = Field(default=None)


class CropStageScheduleUpdate(SQLModel):
    """Replace a stage's target values and weekly bands in one request."""

    targets: ScheduleTargets
    bands: list[ScheduleBandInput]


class CropStageSchedulePublic(SQLModel):
    """A stage's full weekly schedule plus the currently active targets."""

    crop_stage_id: int
    targets: ScheduleTargets
    bands: list[CropStageBandPublic]
    active: ActiveTargets


class CropStageHistory(SQLModel, table=True):
    """One stay of a Crop in a CropStage."""

    id: int | None = Field(default=None, primary_key=True)
    crop_id: int = Field(foreign_key="crop.id", index=True)
    stage_id: int = Field(foreign_key="cropstage.id", index=True)
    entered_at: int = Field(default_factory=lambda: int(time.time() * 1000))
    left_at: int | None = Field(default=None)
    planned_end_at: int | None = Field(default=None)
    reason: str = Field(default="manual")


class CropStageHistoryPublic(SQLModel):
    """Schema for GET responses; stage_name is included for display."""

    id: int
    crop_id: int
    stage_id: int
    stage_name: str | None = Field(default=None)
    entered_at: int
    left_at: int | None = Field(default=None)
    planned_end_at: int | None = Field(default=None)
    reason: str


class CropStageMove(SQLModel):
    """Move a crop to a chosen stage now."""

    stage_id: int
    reason: str = Field(default="manual")


class CropStageDelay(SQLModel):
    """Extend the current stage's deadline by this many days."""

    days: int


class EnvironmentStageSchedulePublic(SQLModel):
    """The schedule an environment follows through its primary crop's stage."""

    environment_id: int
    primary_crop_id: int | None = Field(default=None)
    crop_stage_id: int | None = Field(default=None)
    stage_name: str | None = Field(default=None)
    targets: ScheduleTargets | None = Field(default=None)
    bands: list[CropStageBandPublic] = Field(default_factory=list)
    active: ActiveTargets | None = Field(default=None)
