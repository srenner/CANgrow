from sqlmodel import SQLModel, Field
import time
from shared.models.base_table import BaseTable

class Environment(BaseTable, table=True):
    """
    Represents the Environment that Plants grow in. This could be a room in a building or a tent.
    """

    id: int | None = Field(default=None, primary_key=True)
    node_id: int | None = Field(default=None, foreign_key="node.id", unique=True)
    name: str
    descr: str | None
    environment_profile_id: int | None = Field(default=None, foreign_key="environmentprofile.id")
    sort_order: int = Field(default=0)
    model_config = {"from_attributes": True}

class EnvironmentCreate(SQLModel):
    """Schema for POST requests"""

    node_id: int | None = Field(default=None)
    name: str
    descr: str = Field(default="")
    sort_order: int = Field(default=0)

class EnvironmentPatch(SQLModel):
    """Schema for PATCH requests"""

    node_id: int | None = Field(default=None)
    name: str | None = Field(default=None)
    descr: str = Field(default="")
    environment_profile_id: int | None = Field(default=None)
    sort_order: int | None = Field(default=None)
    is_active: bool | None = Field(default=None)

class EnvironmentPublic(SQLModel):
    """Schema for GET response"""

    id: int
    created_at: int
    updated_at: int
    is_active: bool
    node_id: int | None
    name: str
    descr: str | None = Field(default="")
    environment_profile_id: int | None
    sort_order: int
