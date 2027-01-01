import time
from sqlmodel import Field, SQLModel

class EnvironmentHistory(SQLModel, table=True):
    """
    Represents the true condition for an Environment at the specified [datetime].
    """

    id: int | None = Field(default=None, primary_key=True)
    environment_id: int | None = Field(default=None, foreign_key="environment.id")
    light_status: bool | None
    heat_status: bool | None
    temperature: float | None
    humidity: float | None
    gas: float | None
    datetime: int = Field(default_factory=lambda: int(time.time() * 1000))

class EnvironmentHistoryCreate(SQLModel):
    """Schema for POST requests"""
    
    environment_id: int | None
    light_status: bool | None
    heat_status: bool | None
    temperature: float | None
    humidity: float | None
    gas: float | None

class EnvironmentHistoryPublic(SQLModel):
    """Schema for GET response"""

    id: int | None
    environment_id: int | None
    light_status: bool | None
    heat_status: bool | None
    temperature: float | None
    humidity: float | None
    gas: float | None
    datetime: int

class EnvironmentSnapshot(SQLModel):
    """Latest live reading for one environment, used by list views."""

    environment_id: int
    light_status: bool | None
    heat_status: bool | None
    temperature: float | None
    humidity: float | None
    datetime: int


class EnvironmentHistoryDay(SQLModel):
    """Aggregated readings for one local calendar day."""

    day_start: int
    sample_minutes: int
    temperature_min: float | None
    temperature_avg: float | None
    temperature_max: float | None
    humidity_min: float | None
    humidity_avg: float | None
    humidity_max: float | None
    gas_avg: float | None
    gas_max: float | None
    light_on_minutes: int
    heat_on_minutes: int


class EnvironmentHistoryEvent(SQLModel):
    """Notable change in persisted history. `value` is gap minutes for data_gap."""

    datetime: int
    kind: str
    value: int | None


class EnvironmentHistorySummary(SQLModel):
    """Daily climate totals plus recent events for one environment."""

    days: list[EnvironmentHistoryDay]
    events: list[EnvironmentHistoryEvent]
