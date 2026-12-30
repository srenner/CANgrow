"""In-memory node state with batched write-behind persistence."""

import logging
import threading
import time
from dataclasses import dataclass

from sqlalchemy import Engine
from sqlmodel import select

from cangrow_service.can import protocol
from shared.db import open_session
from shared.models.environment import Environment
from shared.models.node import Node, NodeLiveState
from shared.models.plant import Plant

logger = logging.getLogger(__name__)

WRITE_BEHIND_INTERVAL_MS = 60_000
LINK_REFRESH_INTERVAL_MS = 5_000
REGISTRY_TICK_MS = 1_000


@dataclass(frozen=True, slots=True)
class HelloAdoption:
    node_record_id: int
    hardware_uid: str
    node_type: str
    node_id: int
    status: str
    created: bool


@dataclass(frozen=True, slots=True)
class NodeSnapshot:
    id: int
    hardware_uid: str
    node_type: str
    node_id: int | None


@dataclass(slots=True)
class _CachedNode:
    id: int
    hardware_uid: str
    node_type: str
    node_id: int | None
    status: str
    is_active: bool
    last_seen_at: int | None
    firmware_version: int | None
    protocol_version: int | None
    firmware_reported_at: int | None
    environment_id: int | None = None
    plant_id: int | None = None
    dirty: bool = False


def _prefix_for_node_type(node_type: str) -> str | None:
    if node_type == "environment":
        return protocol.NODE_TYPE_PREFIXES[protocol.NODE_TYPE_ENV]
    if node_type == "plant":
        return protocol.NODE_TYPE_PREFIXES[protocol.NODE_TYPE_PLANT]
    return None


class NodeRegistry:
    """Serves live CAN node state from memory and flushes dirty rows in batches."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._lock = threading.RLock()
        self._nodes_by_id: dict[int, _CachedNode] = {}
        self._nodes_by_can_id: dict[int, _CachedNode] = {}
        self._nodes_by_uid: dict[str, _CachedNode] = {}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._refresh_cache()

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run,
            name="node-registry-writer",
            daemon=True,
        )
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=5.0)
            if thread.is_alive():
                logger.warning("Node registry writer still running after close")
        self._thread = None
        self.flush()

    def _run(self) -> None:
        now = time.monotonic()
        next_refresh = now + LINK_REFRESH_INTERVAL_MS / 1000
        next_flush = now + WRITE_BEHIND_INTERVAL_MS / 1000
        while not self._stop.wait(REGISTRY_TICK_MS / 1000):
            now = time.monotonic()
            if now >= next_refresh:
                try:
                    self._refresh_cache()
                except Exception:
                    logger.exception("Failed to refresh node cache from database")
                next_refresh = now + LINK_REFRESH_INTERVAL_MS / 1000
            if now >= next_flush:
                self.flush()
                next_flush = now + WRITE_BEHIND_INTERVAL_MS / 1000

    def _refresh_cache(self) -> None:
        with open_session(self._engine) as session:
            nodes = session.exec(
                select(Node).where(Node.is_active == True)  # noqa: E712
            ).all()
            environments = session.exec(
                select(Environment).where(
                    Environment.is_active == True,  # noqa: E712
                    Environment.node_id.is_not(None),
                )
            ).all()
            plants = session.exec(
                select(Plant).where(
                    Plant.is_active == True,  # noqa: E712
                    Plant.node_id.is_not(None),
                )
            ).all()

        environment_by_node = {
            environment.node_id: environment.id for environment in environments
        }
        plant_by_node = {plant.node_id: plant.id for plant in plants}

        with self._lock:
            existing = self._nodes_by_id
            by_id: dict[int, _CachedNode] = {}
            by_can_id: dict[int, _CachedNode] = {}
            by_uid: dict[str, _CachedNode] = {}
            for row in nodes:
                if row.id is None:
                    continue
                cached = existing.get(row.id)
                if cached is None:
                    cached = _CachedNode(
                        id=row.id,
                        hardware_uid=row.hardware_uid,
                        node_type=row.node_type,
                        node_id=row.node_id,
                        status=row.status,
                        is_active=row.is_active,
                        last_seen_at=row.last_seen_at,
                        firmware_version=row.firmware_version,
                        protocol_version=row.protocol_version,
                        firmware_reported_at=row.firmware_reported_at,
                    )
                else:
                    cached.hardware_uid = row.hardware_uid
                    cached.node_type = row.node_type
                    cached.node_id = row.node_id
                    cached.status = row.status
                    cached.is_active = row.is_active
                cached.environment_id = environment_by_node.get(row.id)
                cached.plant_id = plant_by_node.get(row.id)
                by_id[cached.id] = cached
                by_uid[cached.hardware_uid] = cached
                if cached.node_id is not None:
                    by_can_id[cached.node_id] = cached
            self._nodes_by_id = by_id
            self._nodes_by_can_id = by_can_id
            self._nodes_by_uid = by_uid

    def flush(self) -> None:
        now_ms = int(time.time() * 1000)
        with self._lock:
            pending = [
                (
                    node.id,
                    node.last_seen_at,
                    node.firmware_version,
                    node.protocol_version,
                    node.firmware_reported_at,
                )
                for node in self._nodes_by_id.values()
                if node.dirty
            ]
            for node in self._nodes_by_id.values():
                node.dirty = False
        if not pending:
            return
        try:
            changed = False
            with open_session(self._engine) as session:
                for (
                    node_id,
                    last_seen_at,
                    firmware_version,
                    protocol_version,
                    firmware_reported_at,
                ) in pending:
                    row = session.get(Node, node_id)
                    if row is None or not row.is_active:
                        continue
                    row.last_seen_at = last_seen_at
                    row.firmware_version = firmware_version
                    row.protocol_version = protocol_version
                    row.firmware_reported_at = firmware_reported_at
                    session.add(row)
                    changed = True
                if changed:
                    session.commit()
        except Exception:
            logger.exception("Failed to flush %d node row(s)", len(pending))
            with self._lock:
                for node_id, *_fields in pending:
                    node = self._nodes_by_id.get(node_id)
                    if node is not None:
                        node.dirty = True
        else:
            logger.debug(
                "Flushed %d node row(s) at %d", len(pending), now_ms
            )

    def live_states(self) -> list[NodeLiveState]:
        with self._lock:
            return [
                NodeLiveState(
                    id=node.id,
                    last_seen_at=node.last_seen_at,
                    firmware_version=node.firmware_version,
                    protocol_version=node.protocol_version,
                    firmware_reported_at=node.firmware_reported_at,
                )
                for node in self._nodes_by_id.values()
                if node.is_active
            ]

    def adopt_hello(
        self,
        token: bytes,
        node_type_code: int,
    ) -> HelloAdoption | None:
        node_type = protocol.NODE_TYPE_NAMES.get(node_type_code)
        prefix = protocol.NODE_TYPE_PREFIXES.get(node_type_code)
        if node_type is None or prefix is None:
            logger.warning(
                "Ignoring HELLO with unsupported node type 0x%02X", node_type_code
            )
            return None

        hardware_uid = prefix + protocol.token_to_string(token)
        now_ms = int(time.time() * 1000)

        with self._lock:
            cached = self._nodes_by_uid.get(hardware_uid)
            if cached is not None and cached.node_type != node_type:
                logger.warning(
                    "HELLO node type %s does not match stored %s for %s; ignoring",
                    node_type,
                    cached.node_type,
                    hardware_uid,
                )
                return None
            if cached is not None and cached.node_id:
                cached.last_seen_at = now_ms
                cached.dirty = True
                return HelloAdoption(
                    node_record_id=cached.id,
                    hardware_uid=cached.hardware_uid,
                    node_type=cached.node_type,
                    node_id=cached.node_id,
                    status=cached.status,
                    created=False,
                )

        with open_session(self._engine) as session:
            node = session.exec(
                select(Node).where(Node.hardware_uid == hardware_uid)
            ).first()
            if node is not None and not node.is_active:
                logger.info("Ignoring HELLO from inactive node %s", hardware_uid)
                return None

            created = node is None
            if node is None:
                node = Node(
                    hardware_uid=hardware_uid,
                    node_type=node_type,
                    node_id=self._allocate_node_id(session),
                    status="discovered",
                )
            elif node.node_type != node_type:
                logger.warning(
                    "HELLO node type %s does not match stored %s for %s; ignoring",
                    node_type,
                    node.node_type,
                    hardware_uid,
                )
                return None
            elif node.node_id is None or node.node_id == 0:
                node.node_id = self._allocate_node_id(session)

            node.last_seen_at = now_ms
            session.add(node)
            try:
                session.commit()
            except Exception:
                session.rollback()
                logger.exception("Failed to persist node %s", hardware_uid)
                return None
            session.refresh(node)
            adoption = HelloAdoption(
                node_record_id=node.id,
                hardware_uid=hardware_uid,
                node_type=node_type,
                node_id=node.node_id,
                status=node.status,
                created=created,
            )

        self._refresh_cache()
        logger.info(
            "%s node %s as %s (node Id %d, status %s)",
            "Adopted" if adoption.created else "Re-provisioned",
            adoption.hardware_uid,
            adoption.node_type,
            adoption.node_id,
            adoption.status,
        )
        return adoption

    def record_presence(
        self,
        frame_name: str,
        token: bytes,
        assigned_id: int,
        status: int,
    ) -> int | None:
        now_ms = int(time.time() * 1000)
        with self._lock:
            node = self._nodes_by_can_id.get(assigned_id)
            if node is None or not node.is_active:
                logger.info(
                    "Ignoring %s from unknown CAN node %d", frame_name, assigned_id
                )
                return None
            prefix = _prefix_for_node_type(node.node_type)
            expected_uid = (
                prefix + protocol.token_to_string(token)
                if prefix is not None
                else None
            )
            if expected_uid != node.hardware_uid:
                logger.warning(
                    "Ignoring %s with token mismatch for CAN node %d",
                    frame_name,
                    assigned_id,
                )
                return None
            if frame_name == "ASSIGN_ACK" and status != protocol.STATUS_OK:
                logger.warning(
                    "Node %d rejected assignment with status 0x%02X",
                    assigned_id,
                    status,
                )
            node.last_seen_at = now_ms
            node.dirty = True
            return node.id

    def record_version(
        self,
        node_id: int,
        fw_version: int,
        protocol_version: int,
    ) -> int | None:
        now_ms = int(time.time() * 1000)
        with self._lock:
            node = self._nodes_by_can_id.get(node_id)
            if node is None or not node.is_active:
                logger.info("Ignoring VERSION from unknown CAN node %d", node_id)
                return None
            node.firmware_version = fw_version
            node.protocol_version = protocol_version
            node.firmware_reported_at = now_ms
            node.dirty = True
            return node.id

    def record_telemetry_node(self, node_id: int) -> NodeSnapshot | None:
        """Update last-seen for an active node and return its current fields."""
        now_ms = int(time.time() * 1000)
        with self._lock:
            node = self._nodes_by_can_id.get(node_id)
            if node is None or not node.is_active:
                return None
            snapshot = NodeSnapshot(
                id=node.id,
                hardware_uid=node.hardware_uid,
                node_type=node.node_type,
                node_id=node.node_id,
            )
            node.last_seen_at = now_ms
            node.dirty = True
            return snapshot

    def find_environment_id_for_node(self, node_id: int) -> int | None:
        with self._lock:
            node = self._nodes_by_id.get(node_id)
            return node.environment_id if node is not None else None

    def find_plant_id_for_node(self, node_id: int) -> int | None:
        with self._lock:
            node = self._nodes_by_id.get(node_id)
            return node.plant_id if node is not None else None

    def has_active_node(self, node_id: int) -> bool:
        return self.active_node_record_id(node_id) is not None

    def node_type_for_record(self, node_record_id: int) -> str | None:
        with self._lock:
            node = self._nodes_by_id.get(node_record_id)
            if node is None or not node.is_active:
                return None
            return node.node_type

    def active_node_record_id(self, node_id: int) -> int | None:
        with self._lock:
            node = self._nodes_by_can_id.get(node_id)
            if node is None or not node.is_active:
                return None
            return node.id

    @staticmethod
    def _allocate_node_id(session) -> int:
        nodes = session.exec(select(Node).where(Node.node_id.is_not(None))).all()
        used = {node.node_id for node in nodes}
        for candidate in range(1, 0x10000):
            if candidate not in used:
                return candidate
        raise RuntimeError("no free node Ids")
