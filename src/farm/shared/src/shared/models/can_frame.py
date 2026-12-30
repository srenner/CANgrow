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
    summary: str = ""
    node_record_id: int | None = None


class CanBusSummary(SQLModel):
    buffered_frames: int
    frames_per_second: float
    last_frame: CanFrameMessage | None = None
    last_frame_age_ms: int | None = None


class CanNodeStatsReport(SQLModel):
    """Per-node CAN counters reported by the service for one node."""

    node_record_id: int
    rx_frames: int
    tx_frames: int
    frames_per_second: float
    last_frame_at: int | None = None


class CanNodeStats(CanNodeStatsReport):
    last_frame_age_ms: int | None = None
    stale: bool = False
