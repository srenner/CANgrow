from typing import Any, Literal

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel

from shared.models.base_table import BaseTable

NodeType = Literal["environment", "plant", "unknown"]
NodeStatus = Literal["discovered", "assigned", "online", "offline", "faulted"]


class Node(BaseTable, table=True):
    """
    Registry of physical CAN nodes. A node may exist before it is linked to an
    Environment or Plant.
    """

    id: int | None = Field(default=None, primary_key=True)
    hardware_uid: str = Field(index=True, unique=True)
    name: str | None = Field(default=None)
    node_type: str
    node_id: int | None = Field(default=None, unique=True)
    status: str = Field(default="discovered")
    last_seen_at: int | None = Field(default=None)
    build_seq: int | None = Field(default=None)
    protocol_version: int | None = Field(default=None)
    firmware_reported_at: int | None = Field(default=None)
    token: str | None = Field(default=None, index=True, unique=True)
    board_id: str | None = Field(default=None)
    is_starter: bool = Field(default=False)
    config: dict[str, Any] | None = Field(
        default=None, sa_column=Column(JSON, nullable=True)
    )


class NodeCreate(SQLModel):
    """Schema for POST requests"""

    hardware_uid: str
    name: str | None = Field(default=None)
    node_type: NodeType
    node_id: int | None = Field(default=None, ge=0, le=65535)
    status: NodeStatus = Field(default="discovered")
    last_seen_at: int | None = Field(default=None)
    board_id: str | None = Field(default=None)


class NodePatch(SQLModel):
    """Schema for PATCH requests"""

    hardware_uid: str | None = Field(default=None)
    name: str | None = Field(default=None)
    node_type: NodeType | None = Field(default=None)
    node_id: int | None = Field(default=None, ge=0, le=65535)
    status: NodeStatus | None = Field(default=None)
    last_seen_at: int | None = Field(default=None)
    is_active: bool | None = Field(default=None)


class NodePublic(SQLModel):
    """Schema for GET response"""

    id: int
    created_at: int
    updated_at: int
    is_active: bool
    hardware_uid: str
    name: str | None
    node_type: str
    node_id: int | None
    status: str
    last_seen_at: int | None
    build_seq: int | None
    protocol_version: int | None
    firmware_reported_at: int | None
    token: str | None
    board_id: str | None
    is_starter: bool
    config: dict[str, Any] | None


class NodeLiveState(SQLModel):
    """Transient live node fields published by the CAN service."""

    id: int
    last_seen_at: int | None = None
    build_seq: int | None = None
    protocol_version: int | None = None
    firmware_reported_at: int | None = None
    board_id: str | None = None
    is_starter: bool = False
