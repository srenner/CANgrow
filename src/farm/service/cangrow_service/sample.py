"""Typed sensor sample shared by the simulator, the sinks, and the API payload."""

from dataclasses import dataclass
from datetime import datetime

from shared.models.reading import ReadingMessage


@dataclass(frozen=True, slots=True)
class Sample:
    """One reading for one environment, captured at a single instant."""

    environment_id: int
    environment_profile_id: int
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
            "environment_profile_id": self.environment_profile_id,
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
            environment_profile_id=self.environment_profile_id,
            light_status=self.light_status,
            heat_status=self.heat_status,
            temperature=self.temperature,
            humidity=self.humidity,
            gas=self.gas,
            at=int(self.captured_at.timestamp() * 1000),
        )
