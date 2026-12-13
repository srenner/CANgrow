"""CANgrow mock data service.

Streams realistic-looking environment readings to the Farm API live endpoint and
persists one aggregated `EnvironmentHistory` row per environment per minute.
One worker thread is started per environment id so every environment gets its
own independent firehose of samples.

The service owns database creation (see `--init-db`); the API does not create
tables. Real CAN bus RX/TX handling is not implemented yet.
"""

import argparse
import logging
import math
import random
import threading
import time
from dataclasses import dataclass
from datetime import datetime

import requests
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from shared.config import Settings
from shared.db import bootstrap_database, build_engine, open_session
from shared.models.environment_history import EnvironmentHistory

logger = logging.getLogger(__name__)

API_PATH = "/live/environment-history"
DEFAULT_API_URL = "http://localhost:8000"
DEFAULT_INTERVAL_SECONDS = 0.1
DEFAULT_PROFILE_ID = 1

MINUTE_MS = 60_000

# Fast relay cycles keep light/heat transitions visible inside the 15-minute
# live chart. Set either cycle to 0 to fall back to realistic behavior
# (daily photoperiod for lights, thermostat hysteresis for heat).
DEFAULT_LIGHT_CYCLE_SECONDS = 300.0
DEFAULT_HEAT_CYCLE_SECONDS = 240.0


@dataclass
class EnvironmentSimulator:
    """Generates plausible sensor readings for one environment.

    Readings follow a simple physical model: lights warm the air, the heater
    cycles around a hysteresis band, humidity responds to temperature and
    heating, and gas (CO2-equivalent ppm) rises while plants respire in the
    dark and falls while they photosynthesize under lights.

    For demos, the lights and heater can instead toggle on fixed cycles so
    their on/off bands are visible in a short live window.
    """

    environment_id: int
    environment_profile_id: int
    rng: random.Random
    base_temperature: float
    base_humidity: float
    base_gas: float
    light_on_hour: float
    light_hours: float
    temperature: float
    humidity: float
    gas: float
    light_status: bool = False
    heat_status: bool = False
    light_cycle_seconds: float = 0.0
    heat_cycle_seconds: float = 0.0
    light_phase_offset: float = 0.0
    heat_phase_offset: float = 0.0
    elapsed_seconds: float = 0.0

    TEMPERATURE_TAU_SECONDS = 180.0
    HUMIDITY_TAU_SECONDS = 300.0
    GAS_TAU_SECONDS = 420.0

    @classmethod
    def create(
        cls,
        environment_id: int,
        environment_profile_id: int,
        rng: random.Random,
        light_cycle_seconds: float = DEFAULT_LIGHT_CYCLE_SECONDS,
        heat_cycle_seconds: float = DEFAULT_HEAT_CYCLE_SECONDS,
    ) -> "EnvironmentSimulator":
        base_temperature = rng.uniform(19.5, 23.5)
        base_humidity = rng.uniform(42.0, 62.0)
        base_gas = rng.uniform(410.0, 470.0)
        light_on_hour = rng.choice((5.0, 6.0, 7.0))
        light_hours = rng.choice((16.0, 18.0))

        simulator = cls(
            environment_id=environment_id,
            environment_profile_id=environment_profile_id,
            rng=rng,
            base_temperature=base_temperature,
            base_humidity=base_humidity,
            base_gas=base_gas,
            light_on_hour=light_on_hour,
            light_hours=light_hours,
            temperature=base_temperature,
            humidity=base_humidity,
            gas=base_gas,
            light_cycle_seconds=light_cycle_seconds,
            heat_cycle_seconds=heat_cycle_seconds,
            light_phase_offset=rng.random(),
            heat_phase_offset=rng.random(),
        )
        # Start near the values the initial light/heat state would settle at,
        # instead of ramping from a generic baseline.
        now = datetime.now()
        if light_cycle_seconds > 0:
            simulator.light_status = simulator._is_demo_on(
                light_cycle_seconds, simulator.light_phase_offset
            )
        else:
            simulator.light_status = simulator._is_light_on(
                simulator._hour_of_day(now)
            )
        if heat_cycle_seconds > 0:
            simulator.heat_status = simulator._is_demo_on(
                heat_cycle_seconds, simulator.heat_phase_offset
            )
        simulator.temperature = simulator._temperature_target(simulator.light_status)
        if simulator.heat_status:
            simulator.temperature = max(
                simulator.temperature, simulator.base_temperature - 0.5
            )
        simulator.temperature += rng.gauss(0.0, 0.25)
        simulator.humidity = simulator._humidity_target(
            simulator.light_status, simulator.heat_status, simulator.temperature
        )
        simulator.gas = simulator._gas_target(simulator.light_status, simulator.heat_status)
        simulator.gas += rng.gauss(0.0, 5.0)
        return simulator

    @staticmethod
    def _hour_of_day(now: datetime) -> float:
        return (
            now.hour
            + now.minute / 60.0
            + now.second / 3600.0
            + now.microsecond / 3_600_000_000.0
        )

    def _is_light_on(self, hour: float) -> bool:
        return (hour - self.light_on_hour) % 24.0 < self.light_hours

    def _is_demo_on(self, cycle_seconds: float, phase_offset: float) -> bool:
        """Half-on/half-off demo cycle driven by elapsed simulated time."""
        phase = (self.elapsed_seconds / cycle_seconds + phase_offset) % 1.0
        return phase < 0.5

    def _temperature_target(self, light_on: bool) -> float:
        if light_on:
            return self.base_temperature + 2.0
        return self.base_temperature - 3.0

    def _humidity_target(
        self, light_on: bool, heat_on: bool, temperature: float
    ) -> float:
        target = self.base_humidity
        target += 5.0 if light_on else -2.0
        target -= 6.0 if heat_on else 0.0
        target -= (temperature - self.base_temperature) * 1.5
        return target

    def _gas_target(self, light_on: bool, heat_on: bool) -> float:
        target = self.base_gas
        target += -30.0 if light_on else 380.0
        target += 60.0 if heat_on else 0.0
        return target

    @staticmethod
    def _relax(current: float, target: float, dt_seconds: float, tau: float) -> float:
        """Move *current* toward *target* with a first-order time constant."""
        alpha = 1.0 - math.exp(-max(dt_seconds, 0.0) / tau)
        return current + (target - current) * alpha

    def sample(self, now: datetime, dt_seconds: float) -> dict[str, object]:
        self.elapsed_seconds += max(dt_seconds, 0.0)

        if self.light_cycle_seconds > 0:
            self.light_status = self._is_demo_on(
                self.light_cycle_seconds, self.light_phase_offset
            )
        else:
            self.light_status = self._is_light_on(self._hour_of_day(now))

        if self.heat_cycle_seconds > 0:
            self.heat_status = self._is_demo_on(
                self.heat_cycle_seconds, self.heat_phase_offset
            )
        else:
            heat_on_threshold = self.base_temperature - 2.0
            heat_off_threshold = self.base_temperature - 1.0
            if self.temperature <= heat_on_threshold:
                self.heat_status = True
            elif self.temperature >= heat_off_threshold:
                self.heat_status = False

        target_temperature = self._temperature_target(self.light_status)
        if self.heat_status:
            target_temperature = max(target_temperature, self.base_temperature - 0.5)

        self.temperature = self._relax(
            self.temperature,
            target_temperature,
            dt_seconds,
            self.TEMPERATURE_TAU_SECONDS,
        )
        self.temperature += self.rng.gauss(0.0, 0.01)
        self.temperature = min(max(self.temperature, 5.0), 40.0)

        target_humidity = self._humidity_target(
            self.light_status, self.heat_status, self.temperature
        )
        self.humidity = self._relax(
            self.humidity,
            target_humidity,
            dt_seconds,
            self.HUMIDITY_TAU_SECONDS,
        )
        self.humidity += self.rng.gauss(0.0, 0.05)
        self.humidity = min(max(self.humidity, 20.0), 95.0)

        target_gas = self._gas_target(self.light_status, self.heat_status)
        self.gas = self._relax(
            self.gas,
            target_gas,
            dt_seconds,
            self.GAS_TAU_SECONDS,
        )
        self.gas += self.rng.gauss(0.0, 1.0)
        self.gas = min(max(self.gas, 350.0), 3000.0)

        return {
            "environment_id": self.environment_id,
            "environment_profile_id": self.environment_profile_id,
            "light_status": self.light_status,
            "heat_status": self.heat_status,
            "temperature": round(self.temperature, 3),
            "humidity": round(self.humidity, 2),
            "gas": round(self.gas, 1),
        }


def persist_environment_minute(
    engine: Engine,
    minute_start_ms: int,
    payload: dict[str, object],
) -> None:
    """Persist the last sample of a closed minute, timestamped at minute start."""
    try:
        record = EnvironmentHistory(
            environment_id=payload["environment_id"],
            environment_profile_id=payload["environment_profile_id"],
            light_status=payload["light_status"],
            heat_status=payload["heat_status"],
            temperature=payload["temperature"],
            humidity=payload["humidity"],
            gas=payload["gas"],
            datetime=minute_start_ms,
        )
        with open_session(engine) as session:
            session.add(record)
            session.commit()
    except (KeyError, ValueError, SQLAlchemyError):
        logger.warning(
            "Environment %s: failed to persist minute %d",
            payload.get("environment_id"),
            minute_start_ms,
            exc_info=True,
        )


def run_environment(
    simulator: EnvironmentSimulator,
    endpoint: str,
    interval_seconds: float,
    stop_event: threading.Event,
    engine: Engine,
) -> None:
    """Post samples and persist minute rows for one environment until stopped."""
    session = requests.Session()
    last_sample = time.monotonic()
    last_summary = last_sample
    last_failure_log = 0.0
    sent = 0
    failures = 0
    bucket_minute_ms: int | None = None
    bucket_payload: dict[str, object] | None = None

    logger.info(
        "Environment %s: streaming to %s every %.3fs",
        simulator.environment_id,
        endpoint,
        interval_seconds,
    )

    try:
        while not stop_event.is_set():
            sample_started = time.monotonic()
            dt_seconds = max(sample_started - last_sample, 0.001)
            last_sample = sample_started

            now_dt = datetime.now()
            payload = simulator.sample(now_dt, dt_seconds)
            minute_start_ms = int(now_dt.timestamp() * 1000) // MINUTE_MS * MINUTE_MS
            if bucket_minute_ms is not None and minute_start_ms != bucket_minute_ms:
                if bucket_payload is not None:
                    persist_environment_minute(
                        engine, bucket_minute_ms, bucket_payload
                    )
            bucket_minute_ms = minute_start_ms
            bucket_payload = payload
            try:
                response = session.post(endpoint, json=payload, timeout=5)
                response.raise_for_status()
                sent += 1
                if failures:
                    logger.info(
                        "Environment %s: recovered after %d failed posts",
                        simulator.environment_id,
                        failures,
                    )
                    failures = 0
            except requests.RequestException as exc:
                failures += 1
                now = time.monotonic()
                if failures == 1 or now - last_failure_log >= 60.0:
                    logger.warning(
                        "Environment %s: post failed (%s); retrying",
                        simulator.environment_id,
                        exc,
                    )
                    last_failure_log = now

            now = time.monotonic()
            if now - last_summary >= 10.0:
                logger.info(
                    "Environment %s: %d sent, %d failed, last temp=%.1f°C "
                    "humidity=%.0f%% gas=%.0f ppm light=%s heat=%s",
                    simulator.environment_id,
                    sent,
                    failures,
                    simulator.temperature,
                    simulator.humidity,
                    simulator.gas,
                    simulator.light_status,
                    simulator.heat_status,
                )
                last_summary = now

            remaining = interval_seconds - (time.monotonic() - sample_started)
            if remaining > 0:
                stop_event.wait(remaining)
    except Exception:
        logger.exception("Environment %s: worker crashed", simulator.environment_id)
    finally:
        # Flush the partially collected minute so a restart loses at most a
        # few seconds of history.
        if bucket_minute_ms is not None and bucket_payload is not None:
            persist_environment_minute(engine, bucket_minute_ms, bucket_payload)
        session.close()
        logger.info(
            "Environment %s: stopped after %d sent, %d failed",
            simulator.environment_id,
            sent,
            failures,
        )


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


def main(argv: list[str] | None = None) -> int:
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

    endpoint = f"{args.api_url.rstrip('/')}{API_PATH}"
    stop_event = threading.Event()
    threads: list[threading.Thread] = []

    for environment_id in environment_ids:
        rng = (
            random.Random()
            if args.seed is None
            else random.Random(args.seed + environment_id)
        )
        simulator = EnvironmentSimulator.create(
            environment_id,
            args.profile_id,
            rng,
            light_cycle_seconds=args.light_cycle,
            heat_cycle_seconds=args.heat_cycle,
        )
        thread = threading.Thread(
            target=run_environment,
            args=(simulator, endpoint, args.interval, stop_event, engine),
            name=f"environment-{environment_id}",
            daemon=True,
        )
        thread.start()
        threads.append(thread)

    logger.info(
        "Simulating environments %s against %s at %.3fs intervals",
        environment_ids,
        endpoint,
        args.interval,
    )

    try:
        while any(thread.is_alive() for thread in threads):
            time.sleep(0.5)
    except KeyboardInterrupt:
        logger.info("Shutting down mock data service")
    finally:
        stop_event.set()
        for thread in threads:
            thread.join(timeout=5.0)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
