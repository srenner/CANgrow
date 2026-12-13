from pathlib import Path
from typing import Any, Dict

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings

# src/farm/database/cangrow.db, resolved from this file so the path does not
# depend on the process working directory.
_DEFAULT_DATABASE_PATH = Path(__file__).resolve().parents[3] / "database" / "cangrow.db"


class Settings(BaseSettings):
    DATABASE_URL: str = Field(
        default=f"sqlite:///{_DEFAULT_DATABASE_PATH}",
        validation_alias=AliasChoices("CANGROW_DATABASE_URL", "DATABASE_URL"),
    )
    CONNECT_ARGS: Dict[str, Any] = {"check_same_thread": False}

settings = Settings
