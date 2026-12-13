"""Command line entry point: parse arguments, wire the service, run it."""

import argparse
import logging
import random
import threading

from shared.config import Settings
from shared.db import bootstrap_database, build_engine

from cangrow_service.config import (
    API_PATH,
    DEFAULT_API_URL,
    DEFAULT_HEAT_CYCLE_SECONDS,
    DEFAULT_INTERVAL_SECONDS,
    DEFAULT_LIGHT_CYCLE_SECONDS,
    DEFAULT_PROFILE_ID,
    ServiceConfig,
)
from cangrow_service.runner import (
    install_signal_handlers,
    start_workers,
    wait_for_shutdown,
)
from cangrow_service.simulation.model import EnvironmentSimulator
from cangrow_service.sinks.history import HistorySink
from cangrow_service.sinks.live import LiveApiSink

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
        "--interval",
        type=float,
        default=DEFAULT_INTERVAL_SECONDS,
        metavar="SECONDS",
        help=(
            "delay between samples per environment "
            f"(default: {DEFAULT_INTERVAL_SECONDS})"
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

    if args.interval <= 0:
        parser.error("--interval must be greater than zero")
    if args.light_cycle < 0 or args.heat_cycle < 0:
        parser.error("--light-cycle and --heat-cycle must be zero or greater")

    settings = Settings()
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
        interval_seconds=args.interval,
        profile_id=args.profile_id,
        seed=args.seed,
        light_cycle_seconds=args.light_cycle,
        heat_cycle_seconds=args.heat_cycle,
    )
    simulators = _build_simulators(config)

    sinks = [
        LiveApiSink(config.endpoint, config.interval_seconds, config.environment_ids),
        HistorySink(engine, config.environment_ids),
    ]
    stop_event = threading.Event()
    install_signal_handlers(stop_event)

    try:
        for sink in sinks:
            sink.start()
        threads = start_workers(
            simulators, sinks, config.interval_seconds, stop_event
        )
        logger.info(
            "Simulating environments %s against %s at %.3fs intervals",
            config.environment_ids,
            config.endpoint,
            config.interval_seconds,
        )
        wait_for_shutdown(threads, sinks, stop_event)
    finally:
        engine.dispose()

    return 0
