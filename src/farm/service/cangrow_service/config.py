"""Service defaults and the resolved run configuration.

The knobs come from the command line, so this module only holds the defaults and
a plain value object; it does not read environment variables.
"""

from dataclasses import dataclass

from shared.rates import DEFAULT_INTERVAL_MS

API_PATH = "/live/environment-history"
DEFAULT_API_URL = "http://localhost:8000"
DEFAULT_PROFILE_ID = 1
DEFAULT_SINK = "mqtt"

# Fast relay cycles keep light/heat transitions visible inside the 15-minute
# live chart. Set either cycle to 0 to fall back to realistic behavior
# (daily photoperiod for lights, thermostat hysteresis for heat).
DEFAULT_LIGHT_CYCLE_SECONDS = 300.0
DEFAULT_HEAT_CYCLE_SECONDS = 240.0


@dataclass(frozen=True, slots=True)
class ServiceConfig:
    """Fully resolved settings for one service run."""

    environment_ids: list[int]
    endpoint: str
    interval_ms: int
    profile_id: int
    seed: int | None
    light_cycle_seconds: float
    heat_cycle_seconds: float
    sink: str
    mqtt_host: str
    mqtt_port: int
