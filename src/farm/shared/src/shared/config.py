from pathlib import Path
from typing import Any, Dict

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings

# src/farm/database/cangrow.db, resolved from this file so the path does not
# depend on the process working directory.
_DEFAULT_DATABASE_PATH = Path(__file__).resolve().parents[3] / "database" / "cangrow.db"
_DEFAULT_RELEASES_PATH = (
    Path(__file__).resolve().parents[3] / "database" / "firmware-releases"
)


class Settings(BaseSettings):
    DATABASE_URL: str = Field(
        default=f"sqlite:///{_DEFAULT_DATABASE_PATH}",
        validation_alias=AliasChoices("CANGROW_DATABASE_URL", "DATABASE_URL"),
    )
    CONNECT_ARGS: Dict[str, Any] = {"check_same_thread": False}
    # Mosquitto is an optional install on the farm node. When disabled, the API
    # skips its subscription and the service falls back to the HTTP live POST.
    MQTT_ENABLED: bool = Field(
        default=True,
        validation_alias=AliasChoices("CANGROW_MQTT_ENABLED", "MQTT_ENABLED"),
    )
    MQTT_HOST: str = Field(
        default="localhost",
        validation_alias=AliasChoices("CANGROW_MQTT_HOST", "MQTT_HOST"),
    )
    MQTT_PORT: int = Field(
        default=1883,
        validation_alias=AliasChoices("CANGROW_MQTT_PORT", "MQTT_PORT"),
    )
    FIRMWARE_RELEASES_DIR: Path = Field(
        default=_DEFAULT_RELEASES_PATH,
        validation_alias=AliasChoices(
            "CANGROW_FIRMWARE_RELEASES_DIR", "FIRMWARE_RELEASES_DIR"
        ),
    )
    CAN_CONTROL_SOCKET: str = Field(
        default="/tmp/cangrow-control.sock",
        validation_alias=AliasChoices(
            "CANGROW_CAN_CONTROL_SOCKET", "CAN_CONTROL_SOCKET"
        ),
    )
