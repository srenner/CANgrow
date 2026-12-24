from sqlmodel import Field, SQLModel

from shared.models.base_table import BaseTable


class CropType(BaseTable, table=True):
    """A kind of crop (e.g. Basil) with its own stages."""

    id: int | None = Field(default=None, primary_key=True)
    name: str
    descr: str | None = Field(default="")


class CropTypeCreate(SQLModel):
    """Schema for POST requests."""

    name: str
    descr: str = Field(default="")


class CropTypePatch(SQLModel):
    """Schema for PATCH requests."""

    name: str | None = Field(default=None)
    descr: str | None = Field(default=None)


class CropTypePublic(SQLModel):
    """Schema for GET responses."""

    id: int
    created_at: int
    updated_at: int
    is_active: bool
    name: str
    descr: str | None = Field(default="")
