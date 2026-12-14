"""Subscribe to MQTT readings and feed them into the live cache.

Runs as a background task on the API event loop. The client reconnects forever;
a broker outage must never stop the API from serving cached data.
"""

import asyncio
import logging
import os
from typing import Awaitable, Callable

import aiomqtt
from pydantic import ValidationError

from shared.config import Settings
from shared.models.reading import ReadingMessage
from shared.mqtt import STATE_SUBSCRIPTION

logger = logging.getLogger(__name__)

CLIENT_ID_PREFIX = "cangrow-api"
KEEPALIVE_SECONDS = 30
RECONNECT_DELAY_SECONDS = 2.0
MAX_RECONNECT_DELAY_SECONDS = 30.0


async def run(ingest: Callable[[ReadingMessage], Awaitable[None]]) -> None:
    settings = Settings()
    delay = RECONNECT_DELAY_SECONDS
    # One id per process: a second API (reload, a test instance) must not take
    # over this session and cut the subscription.
    client_id = f"{CLIENT_ID_PREFIX}-{os.getpid()}"

    while True:
        try:
            async with aiomqtt.Client(
                hostname=settings.MQTT_HOST,
                port=settings.MQTT_PORT,
                identifier=client_id,
                keepalive=KEEPALIVE_SECONDS,
            ) as client:
                delay = RECONNECT_DELAY_SECONDS
                await client.subscribe(STATE_SUBSCRIPTION, qos=1)
                logger.info(
                    "MQTT connected to %s:%s, listening on %s",
                    settings.MQTT_HOST,
                    settings.MQTT_PORT,
                    STATE_SUBSCRIPTION,
                )
                async for message in client.messages:
                    try:
                        reading = ReadingMessage.model_validate_json(message.payload)
                    except ValidationError:
                        logger.warning(
                            "Ignoring invalid reading on %s", message.topic, exc_info=True
                        )
                        continue
                    try:
                        await ingest(reading)
                    except Exception:
                        logger.exception("Failed to ingest reading from %s", message.topic)
        except aiomqtt.MqttError as exc:
            logger.warning(
                "MQTT connection lost (%s); retrying in %.0fs", exc, delay
            )
            await asyncio.sleep(delay)
            delay = min(delay * 2, MAX_RECONNECT_DELAY_SECONDS)
