"""Service defaults and the resolved run configuration.

The knobs come from the command line, so this module only holds the defaults and
a plain value object; it does not read environment variables.
"""

from dataclasses import dataclass

API_PATH = "/live/environment-history"
PLANT_API_PATH = "/live/plant-history"
CAN_FRAMES_PATH = "/live/can-frames"
CAN_NODE_STATS_PATH = "/live/can-node-stats"
NODE_LIVE_PATH = "/live/nodes"
DEFAULT_API_URL = "http://localhost:8000"
DEFAULT_SINK = "mqtt"
SAMPLE_INTERVAL_SECONDS = 0.25

# Fast relay cycles keep light/heat transitions visible inside the 15-minute
# live chart. Set either cycle to 0 to fall back to realistic behavior
# (daily photoperiod for lights, thermostat hysteresis for heat).
DEFAULT_LIGHT_CYCLE_SECONDS = 300.0
DEFAULT_HEAT_CYCLE_SECONDS = 240.0
DEFAULT_CAN_INTERFACE = "socketcan"
DEFAULT_CONTROL_SOCKET = "/tmp/cangrow-control.sock"


@dataclass(frozen=True, slots=True)
class ServiceConfig:
    """Fully resolved settings for one service run."""

    environment_ids: list[int]
    endpoint: str
    seed: int | None
    light_cycle_seconds: float
    heat_cycle_seconds: float
    sink: str
    mqtt_host: str
    mqtt_port: int
    api_url: str = DEFAULT_API_URL
    can_channel: str | None = None
    can_interface: str = DEFAULT_CAN_INTERFACE
    control_socket: str = DEFAULT_CONTROL_SOCKET
