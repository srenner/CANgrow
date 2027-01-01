"""In-memory live node fields pushed by the CAN service.

The service owns fresh presence and firmware fields and posts a full snapshot
once per second. SQLite remains the durable store and is flushed periodically
by the service; API reads overlay this cache so widgets stay live.
"""

import threading
from collections.abc import Iterable
from typing import Any

from shared.models.node import NodeLiveState

_LIVE_FIELDS = (
    "last_seen_at",
    "build_seq",
    "protocol_version",
    "firmware_reported_at",
    "uptime_ms",
    "work_min_ms",
    "work_avg_ms",
    "work_max_ms",
    "work_flags",
    "health_reported_at",
    "work_history",
)

_lock = threading.Lock()
_live: dict[int, NodeLiveState] = {}


def replace_many(states: Iterable[NodeLiveState]) -> int:
    next_states = {state.id: state for state in states}
    with _lock:
        _live.clear()
        _live.update(next_states)
        return len(_live)


def apply(fields: dict[str, Any]) -> dict[str, Any]:
    node_id = fields.get("id")
    if not isinstance(node_id, int):
        return fields
    with _lock:
        live = _live.get(node_id)
    if live is None:
        return fields
    updated = dict(fields)
    for name in _LIVE_FIELDS:
        updated[name] = getattr(live, name)
    return updated
