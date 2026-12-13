"""Sample consumers.

Add a new sink here (CAN TX, MQTT, control policy) instead of growing the sample
loop in `run_environment`.
"""

from cangrow_service.sinks.base import Sink
from cangrow_service.sinks.history import HistorySink
from cangrow_service.sinks.live import LiveApiSink

__all__ = ["HistorySink", "LiveApiSink", "Sink"]
