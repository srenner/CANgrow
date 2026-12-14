"""One environment reading as published on MQTT.

Kept separate from the database models: it is the wire contract between the
service and the API, and it carries the capture time that ``EnvironmentHistory``
stores in ``datetime``.
"""

from sqlmodel import SQLModel


class ReadingMessage(SQLModel):
    environment_id: int
    environment_profile_id: int | None
    light_status: bool | None
    heat_status: bool | None
    temperature: float | None
    humidity: float | None
    gas: float | None
    at: int  # epoch milliseconds
