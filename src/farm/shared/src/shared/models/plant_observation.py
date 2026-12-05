import time
from sqlmodel import Field, SQLModel

class PlantObservation(SQLModel, table=True):
    """
    Subjective notes about a Plant at a given [created_at].
    """

    id: int | None = Field(default=None, primary_key=True)
    plant_id: int = Field(foreign_key="plant.id")
    height_cm: float | None
    subjective_notes: str
    subjective_score: int | None
    created_at: int = Field(default_factory=lambda: int(time.time() * 1000))

class PlantObservationCreate(SQLModel):
    """Schema for POST requests"""

    plant_id: int
    height_cm: float | None
    subjective_notes: str
    subjective_score: int | None

class PlantObservationPublic(SQLModel):
    """Schema for GET response"""

    id: int | None
    plant_id: int
    height_cm: float | None
    subjective_notes: str
    subjective_score: int | None
    created_at: int
