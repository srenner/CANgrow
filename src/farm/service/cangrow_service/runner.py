"""Environment workers and process lifecycle."""

import logging
import signal
import threading
import time
from datetime import datetime

from cangrow_service.rates import NodeRates
from cangrow_service.simulation.model import EnvironmentSimulator
from cangrow_service.sinks.base import Sink

logger = logging.getLogger(__name__)

JOIN_TIMEOUT_SECONDS = 5.0
POLL_SECONDS = 0.5


def run_environment(
    simulator: EnvironmentSimulator,
    sinks: list[Sink],
    rates: NodeRates,
    stop_event: threading.Event,
) -> None:
    """Sample one environment at its current rate and feed every sink."""
    last_sample = time.monotonic()

    try:
        while not stop_event.is_set():
            sample_started = time.monotonic()
            dt_seconds = max(sample_started - last_sample, 0.001)
            last_sample = sample_started

            sample = simulator.sample(datetime.now(), dt_seconds)
            for sink in sinks:
                sink.on_sample(sample)

            # Read each loop: a dial change applies on the next sample.
            interval_seconds = rates.interval_seconds(simulator.environment_id)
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
    rates: NodeRates,
    stop_event: threading.Event,
) -> list[threading.Thread]:
    threads: list[threading.Thread] = []
    for simulator in simulators:
        thread = threading.Thread(
            target=run_environment,
            args=(simulator, sinks, rates, stop_event),
            name=f"environment-{simulator.environment_id}",
            daemon=True,
        )
        thread.start()
        threads.append(thread)
    return threads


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
