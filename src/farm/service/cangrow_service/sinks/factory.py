"""Build the configured transport and history sinks for either service mode."""

import logging

from shared.config import Settings

from cangrow_service.config import SAMPLE_INTERVAL_SECONDS, ServiceConfig
from cangrow_service.sinks.history import HistorySink
from cangrow_service.sinks.live import LiveApiSink
from cangrow_service.sinks.mqtt import MqttSink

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
