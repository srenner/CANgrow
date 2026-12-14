"""MQTT topic names shared by the publisher (service) and subscriber (API)."""

TOPIC_PREFIX = "cangrow"

# Retained "online"/"offline" status, also set as the service's will message.
SERVICE_STATUS_TOPIC = f"{TOPIC_PREFIX}/service/status"


def raw_topic(environment_id: int) -> str:
    """Every reading; history and control consumers."""
    return f"{TOPIC_PREFIX}/env/{environment_id}/raw"


def state_topic(environment_id: int) -> str:
    """Newest reading; retained and throttled for the UI."""
    return f"{TOPIC_PREFIX}/env/{environment_id}/state"


# The API only needs the UI-rate stream, so it subscribes to state messages.
STATE_SUBSCRIPTION = f"{TOPIC_PREFIX}/env/+/state"
