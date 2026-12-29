"""Build the configured transport and history sinks for either service mode."""

import logging

from shared.config import Settings

from cangrow_service.config import (
    PLANT_API_PATH,
    SAMPLE_INTERVAL_SECONDS,
    ServiceConfig,
)
from cangrow_service.sinks.history import HistorySink
from cangrow_service.sinks.live import LiveApiSink
from cangrow_service.sinks.mqtt import MqttSink
from cangrow_service.sinks.plant_history import PlantHistorySink
from cangrow_service.sinks.plant_live import PlantLiveApiSink
from cangrow_service.sinks.plant_mqtt import PlantMqttSink
from cangrow_service.sinks.plant_range import PlantRangeSink

logger = logging.getLogger(__name__)


def build_sinks(
    config: ServiceConfig, engine, settings: Settings
) -> tuple[list, str]:
    if config.sink == "http":
        transport_sink = LiveApiSink(
            config.endpoint, SAMPLE_INTERVAL_SECONDS, config.environment_ids
        )
        destination = config.endpoint
        if not settings.MQTT_ENABLED:
            logger.info("MQTT is disabled; samples go to the HTTP live endpoint")
    else:
        transport_sink = MqttSink(
            config.mqtt_host, config.mqtt_port, config.environment_ids
        )
        destination = f"mqtt://{config.mqtt_host}:{config.mqtt_port}"

    sinks = [transport_sink, HistorySink(engine, config.environment_ids)]
    return sinks, destination


def build_plant_sinks(config: ServiceConfig, engine, settings: Settings) -> list:
    """Build the live and history sinks for plant soil telemetry."""
    if config.sink == "http":
        endpoint = f"{config.api_url.rstrip('/')}{PLANT_API_PATH}"
        transport_sink = PlantLiveApiSink(endpoint)
    else:
        transport_sink = PlantMqttSink(config.mqtt_host, config.mqtt_port)
    return [
        transport_sink,
        PlantHistorySink(engine),
        PlantRangeSink(engine),
    ]
