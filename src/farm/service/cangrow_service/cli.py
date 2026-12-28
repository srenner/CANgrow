"""Command line entry point: parse arguments, wire the service, run it."""

import argparse
import logging

from shared.config import Settings
from shared.db import bootstrap_database, build_engine

from cangrow_service.can.runner import run_can_mode
from cangrow_service.config import (
    API_PATH,
    DEFAULT_API_URL,
    DEFAULT_CAN_INTERFACE,
    DEFAULT_CONTROL_SOCKET,
    DEFAULT_HEAT_CYCLE_SECONDS,
    DEFAULT_LIGHT_CYCLE_SECONDS,
    DEFAULT_SINK,
    ServiceConfig,
)
from cangrow_service.runner import run_simulation
from cangrow_service.seed import seed_database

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
            "Simulate environment readings or bridge real CAN nodes to the "
            "CANgrow API. Without --can-channel, one mock firehose is started "
            "per environment id."
        )
    )
    parser.add_argument(
        "environment_ids",
        nargs="*",
        metavar="ENVIRONMENT_ID",
        help=(
            "mock environment ids to simulate; accepts '1 2 3' or '1,2,3' "
            "(defaults to 1). Not used with --can-channel"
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
    parser.add_argument(
        "--seed-db",
        action="store_true",
        help="create the database and tables, add development seed data, then exit",
    )
    parser.add_argument(
        "--can-channel",
        default=None,
        help=(
            "SocketCAN channel to bridge (e.g. can0); enables real CAN mode "
            "instead of simulation"
        ),
    )
    parser.add_argument(
        "--can-interface",
        default=DEFAULT_CAN_INTERFACE,
        help=f"python-can interface for --can-channel (default: {DEFAULT_CAN_INTERFACE})",
    )
    parser.add_argument(
        "--control-socket",
        default=DEFAULT_CONTROL_SOCKET,
        help=(
            "Unix socket for CAN control commands in real CAN mode "
            f"(default: {DEFAULT_CONTROL_SOCKET})"
        ),
    )
    return parser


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
    if args.can_channel is not None and args.environment_ids:
        parser.error("environment ids cannot be combined with --can-channel")

    settings = Settings()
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

    if args.init_db or args.seed_db:
        if args.seed_db:
            seed_database(engine)
        logger.info(
            "Database %s; exiting",
            "seeded and initialized" if (args.init_db and args.seed_db) else
            "seeded" if args.seed_db else "initialized",
        )
        return 0

    if args.can_channel is not None:
        can_config = ServiceConfig(
            environment_ids=[],
            endpoint=f"{args.api_url.rstrip('/')}{API_PATH}",
            seed=args.seed,
            light_cycle_seconds=args.light_cycle,
            heat_cycle_seconds=args.heat_cycle,
            sink=args.sink,
            mqtt_host=args.mqtt_host or settings.MQTT_HOST,
            mqtt_port=args.mqtt_port or settings.MQTT_PORT,
            api_url=args.api_url,
            can_channel=args.can_channel,
            can_interface=args.can_interface,
            control_socket=args.control_socket,
        )
        return run_can_mode(can_config, engine, settings)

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
        seed=args.seed,
        light_cycle_seconds=args.light_cycle,
        heat_cycle_seconds=args.heat_cycle,
        sink=args.sink,
        mqtt_host=args.mqtt_host or settings.MQTT_HOST,
        mqtt_port=args.mqtt_port or settings.MQTT_PORT,
        api_url=args.api_url,
    )
    return run_simulation(config, engine, settings)
