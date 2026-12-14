"""Command line entry point: parse arguments, wire the service, run it."""

import argparse
import logging
import random
import threading

from shared.config import Settings
from shared.db import bootstrap_database, build_engine
from shared.rates import DEFAULT_INTERVAL_MS, hz_to_interval_ms, validate_interval_ms

from cangrow_service.config import (
    API_PATH,
    DEFAULT_API_URL,
    DEFAULT_HEAT_CYCLE_SECONDS,
    DEFAULT_LIGHT_CYCLE_SECONDS,
    DEFAULT_PROFILE_ID,
    DEFAULT_SINK,
    ServiceConfig,
)
from cangrow_service.rates import NodeRates, start_rate_poller
from cangrow_service.runner import (
    install_signal_handlers,
    start_workers,
    wait_for_shutdown,
)
from cangrow_service.simulation.model import EnvironmentSimulator
from cangrow_service.sinks.history import HistorySink
from cangrow_service.sinks.live import LiveApiSink
from cangrow_service.sinks.mqtt import MqttSink

logger = logging.getLogger(__name__)


def parse_environment_ids(values: list[str]) -> list[int]:
    """Parse ids from positional args, accepting space- or comma-separated lists."""
    environment_ids: list[int] = []
    seen: set[int] = set()

    for value in values:
        for part in value.replace(",", " ").split():
            try:
                environment_id = int(part)
            except ValueError as exc:
                raise ValueError(f"invalid environment id: {part!r}") from exc
            if environment_id <= 0:
                raise ValueError(
                    f"environment id must be positive: {environment_id}"
                )
            if environment_id not in seen:
                seen.add(environment_id)
                environment_ids.append(environment_id)

    return environment_ids


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Stream realistic mock environment readings to the CANgrow API. "
            "One firehose is started per environment id."
        )
    )
    parser.add_argument(
        "environment_ids",
        nargs="*",
        metavar="ENVIRONMENT_ID",
        help=(
            "environment ids to simulate; accepts '1 2 3' or '1,2,3' "
            "(defaults to 1)"
        ),
    )
    parser.add_argument(
        "--api-url",
        default=DEFAULT_API_URL,
        help=f"Farm API base URL (default: {DEFAULT_API_URL})",
    )
    parser.add_argument(
        "--sink",
        choices=("mqtt", "http"),
        default=None,
        help=(
            "where samples go: MQTT, or the legacy HTTP live endpoint "
            "(default: mqtt, or http when CANGROW_MQTT_ENABLED is false)"
        ),
    )
    parser.add_argument(
        "--mqtt-host",
        default=None,
        help="MQTT broker host (default: CANGROW_MQTT_HOST or localhost)",
    )
    parser.add_argument(
        "--mqtt-port",
        type=int,
        default=None,
        help="MQTT broker port (default: CANGROW_MQTT_PORT or 1883)",
    )
    parser.add_argument(
        "--hz",
        type=float,
        default=None,
        metavar="RATE",
        help=(
            "firehose rate for every simulated node, in Hz; per-node overrides "
            f"stored in the database still win (default: {DEFAULT_INTERVAL_MS} ms)"
        ),
    )
    parser.add_argument(
        "--profile-id",
        type=int,
        default=DEFAULT_PROFILE_ID,
        help=f"environment_profile_id to tag samples with (default: {DEFAULT_PROFILE_ID})",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="seed for reproducible simulations",
    )
    parser.add_argument(
        "--light-cycle",
        type=float,
        default=DEFAULT_LIGHT_CYCLE_SECONDS,
        metavar="SECONDS",
        help=(
            "demo on/off cycle for the lights (default: "
            f"{DEFAULT_LIGHT_CYCLE_SECONDS:g}); 0 uses the daily photoperiod"
        ),
    )
    parser.add_argument(
        "--heat-cycle",
        type=float,
        default=DEFAULT_HEAT_CYCLE_SECONDS,
        metavar="SECONDS",
        help=(
            "demo on/off cycle for the heater (default: "
            f"{DEFAULT_HEAT_CYCLE_SECONDS:g}); 0 uses thermostat hysteresis"
        ),
    )
    parser.add_argument(
        "--init-db",
        action="store_true",
        help="create the database and tables, then exit",
    )
    return parser


def _build_simulators(config: ServiceConfig) -> list[EnvironmentSimulator]:
    simulators: list[EnvironmentSimulator] = []
    for environment_id in config.environment_ids:
        rng = (
            random.Random()
            if config.seed is None
            else random.Random(config.seed + environment_id)
        )
        simulators.append(
            EnvironmentSimulator.create(
                environment_id,
                config.profile_id,
                rng,
                light_cycle_seconds=config.light_cycle_seconds,
                heat_cycle_seconds=config.heat_cycle_seconds,
            )
        )
    return simulators


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    if args.light_cycle < 0 or args.heat_cycle < 0:
        parser.error("--light-cycle and --heat-cycle must be zero or greater")
    if args.mqtt_port is not None and not 0 < args.mqtt_port < 65536:
        parser.error("--mqtt-port must be between 1 and 65535")

    settings = Settings()
    try:
        interval_ms = (
            hz_to_interval_ms(args.hz)
            if args.hz is not None
            else validate_interval_ms(settings.FIREHOSE_INTERVAL_MS)
        )
    except ValueError as exc:
        parser.error(
            f"firehose interval must be between 100 and 60000 ms: {exc} "
            "(check --hz and CANGROW_FIREHOSE_INTERVAL_MS)"
        )
    if args.sink is None:
        args.sink = DEFAULT_SINK if settings.MQTT_ENABLED else "http"
    if args.sink == "mqtt" and not settings.MQTT_ENABLED:
        parser.error(
            "MQTT is disabled (CANGROW_MQTT_ENABLED=false); "
            "use --sink http or enable MQTT"
        )
    engine = build_engine(settings)
    try:
        bootstrap_database(engine)
    except Exception:
        logger.exception("Failed to initialize the database at %s", settings.DATABASE_URL)
        return 1

    if args.init_db:
        logger.info("Database initialized; exiting")
        return 0

    try:
        environment_ids = parse_environment_ids(args.environment_ids)
    except ValueError as exc:
        parser.error(str(exc))

    if not environment_ids:
        logger.info("No environment ids provided; simulating environment 1")
        environment_ids = [1]

    config = ServiceConfig(
        environment_ids=environment_ids,
        endpoint=f"{args.api_url.rstrip('/')}{API_PATH}",
        interval_ms=interval_ms,
        profile_id=args.profile_id,
        seed=args.seed,
        light_cycle_seconds=args.light_cycle,
        heat_cycle_seconds=args.heat_cycle,
        sink=args.sink,
        mqtt_host=args.mqtt_host or settings.MQTT_HOST,
        mqtt_port=args.mqtt_port or settings.MQTT_PORT,
    )
    simulators = _build_simulators(config)

    if config.sink == "http":
        transport_sink = LiveApiSink(
            config.endpoint, config.interval_ms / 1000.0, config.environment_ids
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
    rates = NodeRates(config.interval_ms, config.environment_ids)
    try:
        rates.refresh(engine)
    except Exception:
        logger.exception("Failed to load firehose overrides; using the default")

    stop_event = threading.Event()
    install_signal_handlers(stop_event)

    try:
        for sink in sinks:
            sink.start()
        threads = start_workers(simulators, sinks, rates, stop_event)
        threads.append(start_rate_poller(engine, rates, stop_event))
        logger.info(
            "Simulating environments %s at %d ms intervals via %s",
            config.environment_ids,
            config.interval_ms,
            destination,
        )
        wait_for_shutdown(threads, sinks, stop_event)
    finally:
        engine.dispose()

    return 0
