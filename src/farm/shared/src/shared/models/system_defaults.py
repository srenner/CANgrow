from sqlmodel import SQLModel

from shared.defaults import (
    DEFAULT_HUMIDITY_TOLERANCE,
    DEFAULT_LIGHT_BAND_VALUE,
    DEFAULT_TARGET_HUMIDITY,
    DEFAULT_TARGET_TEMPERATURE,
    DEFAULT_TEMPERATURE_TOLERANCE,
)


class SystemDefaultsPublic(SQLModel):
    """Farm-wide defaults used when a profile or band has no explicit value."""

    target_temperature: float | None = DEFAULT_TARGET_TEMPERATURE
    temperature_tolerance: float = DEFAULT_TEMPERATURE_TOLERANCE
    target_humidity: float | None = DEFAULT_TARGET_HUMIDITY
    humidity_tolerance: float = DEFAULT_HUMIDITY_TOLERANCE
    light_band_value: float = DEFAULT_LIGHT_BAND_VALUE
