"""Calibration for the STEMMA capacitive soil sensor.

The sensor's raw capacitance reading is kept on the wire and in
``PlantHistory``. The lookup table maps raw readings to a display/control
percentage and can be adjusted without reflashing nodes.
"""

# (raw capacitance, moisture percent), ordered by raw value.
SOIL_MOISTURE_TABLE: tuple[tuple[float, float], ...] = (
    (200.0, 0.0),
    (2000.0, 100.0),
)


def moisture_percent(raw: float | None) -> float | None:
    """Map a raw capacitance reading to 0-100 percent, clamped at the ends."""
    if raw is None:
        return None

    first_raw, first_percent = SOIL_MOISTURE_TABLE[0]
    if raw <= first_raw:
        return first_percent

    for (low_raw, low_percent), (high_raw, high_percent) in zip(
        SOIL_MOISTURE_TABLE, SOIL_MOISTURE_TABLE[1:]
    ):
        if raw <= high_raw:
            span = high_raw - low_raw
            if span <= 0:
                return high_percent
            ratio = (raw - low_raw) / span
            return low_percent + ratio * (high_percent - low_percent)

    return SOIL_MOISTURE_TABLE[-1][1]
