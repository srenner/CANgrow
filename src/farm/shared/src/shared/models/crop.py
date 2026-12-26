from sqlmodel import Field, SQLModel
from shared.models.base_table import BaseTable
from shared.models.plant import PlantPublic

class Crop(BaseTable, table=True):
    """
    A Crop is a batch of plants grown together at the same time.
    """

    id: int | None = Field(default=None, primary_key=True)
    name: str | None
    descr: str | None
    batch_number: str | None
    start_date: int | None
    end_date: int | None
    environment_id: int | None = Field(
        default=None, foreign_key="environment.id", index=True
    )
    crop_type_id: int | None = Field(
        default=None, foreign_key="croptype.id", index=True
    )


class CropCreate(SQLModel):
    """Schema for POST requests"""

    name: str
    descr: str = Field(default="")
    batch_number: str | None = Field(default=None)
    start_date: int | None = Field(default=None)
    end_date: int | None = Field(default=None)
    environment_id: int | None = Field(default=None)
    crop_type_id: int | None = Field(default=None)
    stage_id: int | None = Field(default=None)


class CropPatch(SQLModel):
    """Schema for PATCH requests"""

    name: str | None = Field(default=None)
    descr: str | None = Field(default=None)
    batch_number: str | None = Field(default=None)
    start_date: int | None = Field(default=None)
    end_date: int | None = Field(default=None)
    environment_id: int | None = Field(default=None)
    crop_type_id: int | None = Field(default=None)


class CropPublic(SQLModel):
    """Schema for GET response"""

    id: int
    created_at: int
    updated_at: int
    is_active: bool
    name: str | None
    descr: str | None
    batch_number: str | None
    start_date: int | None
    end_date: int | None
    environment_id: int | None
    crop_type_id: int | None


class CropPlantAssignment(SQLModel):
    """Plants to attach to a crop."""

    plant_ids: list[int]


class PlantMove(SQLModel):
    """A plant that was reassigned from another crop or environment."""

    plant_id: int
    previous_crop_id: int | None = Field(default=None)
    previous_crop_name: str | None = Field(default=None)
    previous_environment_id: int | None = Field(default=None)


class CropPlantAssignmentResult(SQLModel):
    """Result of attaching plants to a crop."""

    assigned: list[PlantPublic]
    moved: list[PlantMove]
