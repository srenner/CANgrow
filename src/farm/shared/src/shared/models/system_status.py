from typing import Literal

from sqlmodel import SQLModel

ServiceMode = Literal["mqtt", "http"]


class ServiceHeartbeat(SQLModel):
    """Latest heartbeat posted by the CAN service."""

    mode: ServiceMode
    mqtt_connected: bool | None = None
    can_connected: bool | None = None


class SystemStatusPublic(SQLModel):
    """Resolved service liveness and its active telemetry transport."""

    mode: ServiceMode | None = None
    online: bool = False
    mqtt_connected: bool | None = None
    can_connected: bool | None = None
    last_seen_at: int | None = None
