from sqlmodel import Field, SQLModel

from shared.defaults import (
    DEFAULT_HUMIDITY_TOLERANCE,
    DEFAULT_TARGET_HUMIDITY,
    DEFAULT_TARGET_TEMPERATURE,
    DEFAULT_TEMPERATURE_TOLERANCE,
)
from shared.models.base_table import BaseTable


class EnvironmentProfile(BaseTable, table=True):
    """
    Represents a grouping of EnvironmentTarget settings.

    Examples:
        - "Seedling": Lights are on continuously.
        - "Growth Stage": Lights are on 18h per day.
    """

    id: int | None = Field(default=None, primary_key=True)
    name: str
    descr: str | None
    target_temperature: float | None = Field(default=DEFAULT_TARGET_TEMPERATURE)
    temperature_tolerance: float | None = Field(default=DEFAULT_TEMPERATURE_TOLERANCE)
    target_humidity: float | None = Field(default=DEFAULT_TARGET_HUMIDITY)
    humidity_tolerance: float | None = Field(default=DEFAULT_HUMIDITY_TOLERANCE)


class EnvironmentProfileCreate(SQLModel):
    """Schema for POST requests"""

    name: str
    descr: str = Field(default="")
    target_temperature: float | None = Field(default=DEFAULT_TARGET_TEMPERATURE)
    temperature_tolerance: float | None = Field(default=DEFAULT_TEMPERATURE_TOLERANCE)
    target_humidity: float | None = Field(default=DEFAULT_TARGET_HUMIDITY)
    humidity_tolerance: float | None = Field(default=DEFAULT_HUMIDITY_TOLERANCE)


class EnvironmentProfilePatch(SQLModel):
    """Schema for PATCH requests"""

    name: str | None = Field(default=None)
    descr: str | None = Field(default=None)
    target_temperature: float | None = Field(default=None)
    temperature_tolerance: float | None = Field(default=None)
    target_humidity: float | None = Field(default=None)
    humidity_tolerance: float | None = Field(default=None)
    is_active: bool | None = Field(default=None)


class EnvironmentProfilePublic(SQLModel):
    """Schema for GET response"""

    id: int
    created_at: int
    updated_at: int
    is_active: bool
    name: str
    descr: str | None = Field(default="")
    target_temperature: float | None = Field(default=DEFAULT_TARGET_TEMPERATURE)
    temperature_tolerance: float | None = Field(default=DEFAULT_TEMPERATURE_TOLERANCE)
    target_humidity: float | None = Field(default=DEFAULT_TARGET_HUMIDITY)
    humidity_tolerance: float | None = Field(default=DEFAULT_HUMIDITY_TOLERANCE)
