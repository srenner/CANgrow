from sqlmodel import SQLModel


class SystemTimePublic(SQLModel):
    """The farm's clock and timezone, used by clients to render timestamps."""

    now: int
    timezone: str | None = None
    utc_offset_minutes: int = 0
