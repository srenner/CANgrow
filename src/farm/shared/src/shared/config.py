from pathlib import Path
from typing import Any, Dict

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings

from shared.rates import DEFAULT_INTERVAL_MS

# src/farm/database/cangrow.db, resolved from this file so the path does not
# depend on the process working directory.
_DEFAULT_DATABASE_PATH = Path(__file__).resolve().parents[3] / "database" / "cangrow.db"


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
    # Firehose interval for every node: 100 ms (10/s) to 60000 ms (1/min).
    # A row in node_rate overrides it for one node.
    FIREHOSE_INTERVAL_MS: int = Field(
        default=DEFAULT_INTERVAL_MS,
        validation_alias=AliasChoices(
            "CANGROW_FIREHOSE_INTERVAL_MS", "FIREHOSE_INTERVAL_MS"
        ),
    )

settings = Settings
