"""Environment workers and process lifecycle."""

import logging
import random
import signal
import threading
import time
from datetime import datetime

from shared.config import Settings

from cangrow_service.config import SAMPLE_INTERVAL_SECONDS, ServiceConfig
from cangrow_service.heartbeat import build_service_heartbeat
from cangrow_service.simulation.model import EnvironmentSimulator
from cangrow_service.sinks.base import Sink
from cangrow_service.sinks.factory import build_sinks
from cangrow_service.stages import StageAdvancer

logger = logging.getLogger(__name__)

JOIN_TIMEOUT_SECONDS = 5.0
POLL_SECONDS = 0.5


def run_environment(
    simulator: EnvironmentSimulator,
    sinks: list[Sink],
    interval_seconds: float,
    stop_event: threading.Event,
) -> None:
    """Sample one environment at the configured rate and feed every sink."""
    last_sample = time.monotonic()

    try:
        while not stop_event.is_set():
            sample_started = time.monotonic()
            dt_seconds = max(sample_started - last_sample, 0.001)
            last_sample = sample_started

            sample = simulator.sample(datetime.now(), dt_seconds)
            for sink in sinks:
                sink.on_sample(sample)

            remaining = interval_seconds - (time.monotonic() - sample_started)
            if remaining > 0:
                stop_event.wait(remaining)
    except Exception:
        logger.exception("Environment %s: worker crashed", simulator.environment_id)
    finally:
        # Flush this environment's partial state so a restart loses little.
        for sink in sinks:
            sink.flush(simulator.environment_id)


def start_workers(
    simulators: list[EnvironmentSimulator],
    sinks: list[Sink],
    interval_seconds: float,
    stop_event: threading.Event,
) -> list[threading.Thread]:
    threads: list[threading.Thread] = []
    for simulator in simulators:
        thread = threading.Thread(
            target=run_environment,
            args=(simulator, sinks, interval_seconds, stop_event),
            name=f"environment-{simulator.environment_id}",
            daemon=True,
        )
        thread.start()
        threads.append(thread)
    return threads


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
                rng,
                light_cycle_seconds=config.light_cycle_seconds,
                heat_cycle_seconds=config.heat_cycle_seconds,
            )
        )
    return simulators


def run_simulation(config: ServiceConfig, engine, settings: Settings) -> int:
    """Run the mock environment workers until shutdown."""
    simulators = _build_simulators(config)
    sinks, destination = build_sinks(config, engine, settings)
    heartbeat = build_service_heartbeat(config, sinks)

    stop_event = threading.Event()
    install_signal_handlers(stop_event)
    stage_advancer = StageAdvancer(engine)

    try:
        stage_advancer.start()
        for sink in sinks:
            sink.start()
        heartbeat.start()
        threads = start_workers(
            simulators, sinks, SAMPLE_INTERVAL_SECONDS, stop_event
        )
        logger.info(
            "Simulating environments %s at %d ms intervals via %s",
            config.environment_ids,
            round(SAMPLE_INTERVAL_SECONDS * 1000),
            destination,
        )
        wait_for_shutdown(threads, sinks, stop_event)
    finally:
        heartbeat.close()
        stage_advancer.stop()
        engine.dispose()

    return 0


def install_signal_handlers(stop_event: threading.Event) -> None:
    """Turn SIGINT/SIGTERM into a cooperative shutdown; main thread only."""
    if threading.current_thread() is not threading.main_thread():
        return

    def _handle(signum: int, _frame: object) -> None:
        logger.info("Received %s; shutting down", signal.Signals(signum).name)
        stop_event.set()

    for handled in (signal.SIGINT, signal.SIGTERM):
        signal.signal(handled, _handle)


def wait_for_shutdown(
    threads: list[threading.Thread],
    sinks: list[Sink],
    stop_event: threading.Event,
) -> None:
    """Block until the workers stop, then close sinks in a defined order."""
    try:
        while any(thread.is_alive() for thread in threads):
            if stop_event.wait(POLL_SECONDS):
                break
    except KeyboardInterrupt:  # fallback if a handler could not be installed
        logger.info("Shutting down mock data service")
    finally:
        stop_event.set()
        for thread in threads:
            thread.join(timeout=JOIN_TIMEOUT_SECONDS)
            if thread.is_alive():
                logger.warning(
                    "%s did not stop within %.1fs",
                    thread.name,
                    JOIN_TIMEOUT_SECONDS,
                )
        # Workers have flushed their partial minutes by now.
        for sink in sinks:
            sink.close()
