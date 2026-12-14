"""Per-node firehose interval overrides.

A row means "this node sends at this interval instead of the system default".
No row means inherit. Keying by ``(kind, node_id)`` lets environment and plant
nodes share one mechanism; a future node type only adds a kind.
"""

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel

from shared.models.base_table import BaseTable

ENVIRONMENT_KIND = "environment"
PLANT_KIND = "plant"
NODE_KINDS = (ENVIRONMENT_KIND, PLANT_KIND)


class NodeRate(BaseTable, table=True):
    """One node's override; its absence is the inherit signal."""

    __table_args__ = (
        UniqueConstraint("kind", "node_id", name="uq_node_rate_kind_node"),
    )

    id: int | None = Field(default=None, primary_key=True)
    kind: str = Field(index=True)
    node_id: int = Field(index=True)
    interval_ms: int


class NodeRatePublic(SQLModel):
    """Schema for GET responses."""

    id: int
    kind: str
    node_id: int
    interval_ms: int


class NodeRateUpsert(SQLModel):
    """Schema for setting an override."""

    interval_ms: int
