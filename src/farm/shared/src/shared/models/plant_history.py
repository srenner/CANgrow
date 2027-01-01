import time
from sqlmodel import Field, SQLModel

class PlantHistory(SQLModel, table=True):
    """
    Represents a status of a Plant at the specified [datetime].

    ``soil_moisture`` is the raw capacitive reading; API responses derive
    ``soil_moisture_percent`` from the shared lookup table.
    """

    id: int | None = Field(default=None, primary_key=True)
    plant_id: int = Field(foreign_key="plant.id")
    soil_moisture: float | None
    soil_temperature: float | None
    datetime: int = Field(default_factory=lambda: int(time.time() * 1000))

class PlantHistoryCreate(SQLModel):
    """Schema for POST requests"""

    plant_id: int
    soil_moisture: float | None
    soil_temperature: float | None

class PlantHistoryPublic(SQLModel):
    """Schema for GET response"""

    id: int | None
    plant_id: int
    soil_moisture: float | None
    soil_moisture_percent: float | None = None
    soil_temperature: float | None
    datetime: int


class PlantLiveReading(SQLModel):
    """Recent live soil reading for one plant, including sensor health."""

    plant_id: int
    soil_moisture: float | None
    soil_moisture_percent: float | None = None
    soil_temperature: float | None
    sensor_fault: bool = False
    flow_stalled: bool = False
    datetime: int


class PlantHistoryDay(SQLModel):
    """Aggregated soil readings for one local calendar day."""

    day_start: int
    sample_minutes: int
    soil_moisture_min: float | None
    soil_moisture_avg: float | None
    soil_moisture_max: float | None
    soil_temperature_min: float | None
    soil_temperature_avg: float | None
    soil_temperature_max: float | None


class PlantHistoryEvent(SQLModel):
    """Notable change in persisted history. `value` is gap minutes for data_gap."""

    datetime: int
    kind: str
    value: int | None


class PlantHistoryStageSummary(SQLModel):
    """Aggregated soil readings for one crop stage."""

    id: int
    stage_name: str | None
    entered_at: int
    left_at: int | None
    sample_minutes: int
    soil_moisture_min: float | None
    soil_moisture_avg: float | None
    soil_moisture_max: float | None
    soil_temperature_min: float | None
    soil_temperature_avg: float | None
    soil_temperature_max: float | None


class PlantHistorySummary(SQLModel):
    """Daily soil totals, recent events, and stage readings for one plant."""

    days: list[PlantHistoryDay]
    events: list[PlantHistoryEvent]
    stages: list[PlantHistoryStageSummary]
