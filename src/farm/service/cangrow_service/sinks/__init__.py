"""Sample consumers.

Add a new sink here (CAN TX, MQTT, control policy) instead of growing the sample
loop in `run_environment`.
"""

from cangrow_service.sinks.base import PlantSink, Sink
from cangrow_service.sinks.history import HistorySink
from cangrow_service.sinks.live import LiveApiSink
from cangrow_service.sinks.mqtt import MqttSink
from cangrow_service.sinks.plant_history import PlantHistorySink
from cangrow_service.sinks.plant_live import PlantLiveApiSink
from cangrow_service.sinks.plant_mqtt import PlantMqttSink

__all__ = [
    "HistorySink",
    "LiveApiSink",
    "MqttSink",
    "PlantHistorySink",
    "PlantLiveApiSink",
    "PlantMqttSink",
    "PlantSink",
    "Sink",
]
