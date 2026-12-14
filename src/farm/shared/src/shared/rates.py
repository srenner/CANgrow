"""Firehose interval bounds shared by the service, the API, and the UI.

A node's rate is stored as a millisecond interval: 100 ms (ten sends per second)
up to 60000 ms (one per minute). Integers avoid float drift; layers that think
in Hz convert with the helpers here.
"""

MIN_INTERVAL_MS = 100
MAX_INTERVAL_MS = 60_000
DEFAULT_INTERVAL_MS = 250


def validate_interval_ms(interval_ms: int) -> int:
    """Return the interval, or raise if it is outside the supported range."""
    if interval_ms < MIN_INTERVAL_MS or interval_ms > MAX_INTERVAL_MS:
        raise ValueError(
            f"interval must be between {MIN_INTERVAL_MS} and {MAX_INTERVAL_MS} ms"
        )
    return interval_ms


def hz_to_interval_ms(hz: float) -> int:
    """Rate in Hz to the nearest whole millisecond interval."""
    if hz <= 0:
        raise ValueError("rate must be greater than zero")
    return validate_interval_ms(round(1000.0 / hz))


def interval_ms_to_hz(interval_ms: int) -> float:
    """Interval in milliseconds to a rate in Hz, rounded for display."""
    return round(1000.0 / validate_interval_ms(interval_ms), 3)
