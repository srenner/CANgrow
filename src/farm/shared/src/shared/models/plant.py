from sqlmodel import Field, SQLModel
from shared.models.base_table import BaseTable


class Plant(BaseTable, table=True):
    """
    A Plant node that monitors a single real world plant.
    """

    id: int | None = Field(default=None, primary_key=True)
    node_id: int | None = Field(default=None, foreign_key="node.id", unique=True)
    species: str
    name: str
    environment_id: int | None = Field(default=None, foreign_key="environment.id")
    crop_id: int | None = Field(default=None, foreign_key="crop.id", index=True)
    auto_watering: bool
    sort_order: int = Field(default=0)
    soil_moisture_min: float | None = Field(default=None)
    soil_moisture_max: float | None = Field(default=None)
    soil_temperature_min: float | None = Field(default=None)
    soil_temperature_max: float | None = Field(default=None)

class PlantCreate(SQLModel):
    """Schema for POST requests"""

    node_id: int | None = Field(default=None)
    species: str
    name: str
    environment_id: int | None = Field(default=None)
    crop_id: int | None = Field(default=None)
    auto_watering: bool
    sort_order: int
    soil_moisture_min: float | None = Field(default=None)
    soil_moisture_max: float | None = Field(default=None)
    soil_temperature_min: float | None = Field(default=None)
    soil_temperature_max: float | None = Field(default=None)

class PlantPatch(SQLModel):
    """Schema for PATCH requests"""

    name: str | None = Field(default=None)
    soil_moisture_min: float | None = Field(default=None)
    soil_moisture_max: float | None = Field(default=None)
    soil_temperature_min: float | None = Field(default=None)
    soil_temperature_max: float | None = Field(default=None)

class PlantPublic(SQLModel):
    """Schema for GET response"""

    id: int
    created_at: int
    updated_at: int
    is_active: bool
    node_id: int | None
    species: str
    name: str
    environment_id: int | None
    crop_id: int | None
    auto_watering: bool
    sort_order: int
    soil_moisture_min: float | None = Field(default=None)
    soil_moisture_max: float | None = Field(default=None)
    soil_temperature_min: float | None = Field(default=None)
    soil_temperature_max: float | None = Field(default=None)
