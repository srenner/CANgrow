"""Adafruit STEMMA soil sensor adapter.

The sensor exposes an uncalibrated capacitive reading (about 200 dry to 2000
wet) and a temperature in degrees Celsius. Both come from the seesaw at the
configured I2C address.
"""

from adafruit_seesaw.seesaw import Seesaw

from config import SOIL_SENSOR_ADDRESS


class SoilSensor:
    def __init__(self, i2c, address=SOIL_SENSOR_ADDRESS):
        self._sensor = Seesaw(i2c, addr=address)

    def read(self):
        """Return ``(moisture_raw, temperature_c)``."""
        moisture_raw = self._sensor.moisture_read()
        temperature = self._sensor.get_temp()
        return moisture_raw, temperature
