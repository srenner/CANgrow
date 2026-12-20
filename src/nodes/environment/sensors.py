"""BME688 adapter.

The library units are degrees Celsius, relative humidity percent, and gas
resistance in ohms. ``gas`` can be ``None`` before the heater stabilizes; that
is not a fault.

``adafruit_bme680`` rate-limits itself (``refresh_rate`` defaults to 10 Hz), so
reading temperature, humidity, and gas back-to-back performs one measurement.
"""

import adafruit_bme680

from config import BME688_ADDRESS


class BME688Sensor:
    def __init__(self, i2c, address=BME688_ADDRESS):
        self._sensor = adafruit_bme680.Adafruit_BME680_I2C(i2c, address=address)

    def read(self):
        """Return ``(temperature_c, humidity_pct, gas_ohms)``."""
        temperature = self._sensor.temperature
        humidity = self._sensor.relative_humidity
        gas = self._sensor.gas
        return temperature, humidity, gas
