"""Typed sensor sample shared by the simulator, the sinks, and the API payload."""

from dataclasses import dataclass
from datetime import datetime

from shared.models.reading import PlantReadingMessage, ReadingMessage


@dataclass(frozen=True, slots=True)
class Sample:
    """One reading for one environment, captured at a single instant."""

    environment_id: int
    light_status: bool
    heat_status: bool
    temperature: float
    humidity: float
    gas: float
    captured_at: datetime

    def to_payload(self) -> dict[str, object]:
        """Body for the API live endpoint.

        Spelled out instead of `dataclasses.asdict` so internal fields such as
        `captured_at` cannot leak onto the wire.
        """
        return {
            "environment_id": self.environment_id,
            "light_status": self.light_status,
            "heat_status": self.heat_status,
            "temperature": self.temperature,
            "humidity": self.humidity,
            "gas": self.gas,
        }

    def to_reading(self) -> ReadingMessage:
        """MQTT wire form; capture time becomes epoch milliseconds."""
        return ReadingMessage(
            environment_id=self.environment_id,
            light_status=self.light_status,
            heat_status=self.heat_status,
            temperature=self.temperature,
            humidity=self.humidity,
            gas=self.gas,
            at=int(self.captured_at.timestamp() * 1000),
        )


@dataclass(frozen=True, slots=True)
class PlantSample:
    """One soil reading for one plant, captured at a single instant."""

    plant_id: int
    soil_moisture: float | None
    soil_temperature: float | None
    sensor_fault: bool
    flow_stalled: bool
    captured_at: datetime

    def to_payload(self) -> dict[str, object]:
        return self.to_reading().model_dump()

    def to_reading(self) -> PlantReadingMessage:
        return PlantReadingMessage(
            plant_id=self.plant_id,
            soil_moisture=self.soil_moisture,
            soil_temperature=self.soil_temperature,
            sensor_fault=self.sensor_fault,
            flow_stalled=self.flow_stalled,
            at=int(self.captured_at.timestamp() * 1000),
        )
