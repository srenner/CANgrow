from sqlmodel import Field, SQLModel
from shared.models.base_table import BaseTable

class CameraLink(BaseTable, table=True):
    """
    Represents an IP camera located in an Environment or pointed at a specific Plant.
    """

    id: int | None = Field(default=None, primary_key=True)
    plant_id: int | None = Field(default=None, foreign_key="plant.id")
    environment_id: int | None = Field(default=None, foreign_key="environment.id")
    photo_url: str | None
    video_url: str | None
    descr: str | None
    sort_order: int = Field(default=0)

class CameraLinkCreate(SQLModel):
    """Schema for POST requests"""

    plant_id: int | None = Field(default=None)
    environment_id: int | None = Field(default=None)
    photo_url: str | None = Field(default=None)
    video_url: str | None = Field(default=None)
    descr: str | None = Field(default=None)
    sort_order: int = Field(default=0)

class CameraLinkPatch(SQLModel):
    """Schema for PATCH requests"""

    plant_id: int | None = Field(default=None)
    environment_id: int | None = Field(default=None)
    photo_url: str | None = Field(default=None)
    video_url: str | None = Field(default=None)
    descr: str | None = Field(default=None)
    sort_order: int | None = Field(default=None)
    is_active: bool | None = Field(default=None)

class CameraLinkPublic(SQLModel):
    """Schema for GET response"""

    id: int
    created_at: int
    updated_at: int
    is_active: bool
    plant_id: int | None
    environment_id: int | None
    photo_url: str | None
    video_url: str | None
    descr: str | None
    sort_order: int
