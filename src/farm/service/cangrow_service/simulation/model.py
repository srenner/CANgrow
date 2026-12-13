"""Pure physical model of one environment; contains no I/O."""

import math
import random
from dataclasses import dataclass
from datetime import datetime

from cangrow_service.config import (
    DEFAULT_HEAT_CYCLE_SECONDS,
    DEFAULT_LIGHT_CYCLE_SECONDS,
)
from cangrow_service.sample import Sample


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

    def sample(self, now: datetime, dt_seconds: float) -> Sample:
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

        return Sample(
            environment_id=self.environment_id,
            environment_profile_id=self.environment_profile_id,
            light_status=self.light_status,
            heat_status=self.heat_status,
            temperature=round(self.temperature, 3),
            humidity=round(self.humidity, 2),
            gas=round(self.gas, 1),
            captured_at=now,
        )
