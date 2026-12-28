"""Raw CAN frame tapped from the bus for the live bus terminal."""

from typing import Literal

from sqlmodel import SQLModel

CanFrameDirection = Literal["rx", "tx"]


class CanFrameMessage(SQLModel):
    timestamp: int  # epoch milliseconds
    direction: CanFrameDirection
    can_id: int
    data: str  # uppercase hex bytes without separators
    label: str


class CanBusSummary(SQLModel):
    buffered_frames: int
    frames_per_second: float
    last_frame: CanFrameMessage | None = None
    last_frame_age_ms: int | None = None
