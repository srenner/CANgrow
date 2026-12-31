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
    build_seq: int | None
    protocol_version: int | None
    firmware_reported_at: int | None
    token: str | None = None
    board_id: str | None = None
    is_starter: bool = False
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
        self._starter_chunks: dict[int, dict] = {}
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
                        build_seq=row.build_seq,
                        protocol_version=row.protocol_version,
                        firmware_reported_at=row.firmware_reported_at,
                        token=row.token,
                        board_id=row.board_id,
                        is_starter=row.is_starter,
                    )
                else:
                    cached.hardware_uid = row.hardware_uid
                    cached.node_type = row.node_type
                    cached.node_id = row.node_id
                    cached.status = row.status
                    cached.is_active = row.is_active
                    cached.token = row.token
                    cached.board_id = row.board_id
                    cached.is_starter = row.is_starter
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
                    node.build_seq,
                    node.protocol_version,
                    node.firmware_reported_at,
                    node.is_starter,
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
                    build_seq,
                    protocol_version,
                    firmware_reported_at,
                    is_starter,
                ) in pending:
                    row = session.get(Node, node_id)
                    if row is None or not row.is_active:
                        continue
                    row.last_seen_at = last_seen_at
                    row.build_seq = build_seq
                    row.protocol_version = protocol_version
                    row.firmware_reported_at = firmware_reported_at
                    row.is_starter = is_starter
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
                    build_seq=node.build_seq,
                    protocol_version=node.protocol_version,
                    firmware_reported_at=node.firmware_reported_at,
                    board_id=node.board_id,
                    is_starter=node.is_starter,
                )
                for node in self._nodes_by_id.values()
                if node.is_active
            ]

    def _clear_links(self, session, node_record_id: int) -> None:
        environments = session.exec(
            select(Environment).where(
                Environment.node_id == node_record_id,
                Environment.is_active == True,  # noqa: E712
            )
        ).all()
        for environment in environments:
            environment.node_id = None
            session.add(environment)
        plants = session.exec(
            select(Plant).where(
                Plant.node_id == node_record_id,
                Plant.is_active == True,  # noqa: E712
            )
        ).all()
        for plant in plants:
            plant.node_id = None
            session.add(plant)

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

        token_string = protocol.token_to_string(token)
        hardware_uid = prefix + token_string
        is_starter = node_type_code == protocol.NODE_TYPE_STARTER
        now_ms = int(time.time() * 1000)

        with open_session(self._engine) as session:
            node = session.exec(
                select(Node).where(Node.hardware_uid == hardware_uid)
            ).first()
            if node is None:
                node = session.exec(
                    select(Node).where(Node.token == token_string)
                ).first()
            if node is not None and not node.is_active:
                logger.info("Ignoring HELLO from inactive node %s", node.hardware_uid)
                return None

            created = node is None
            previous_type = None if node is None else node.node_type
            if node is None:
                node = Node(
                    hardware_uid=hardware_uid,
                    node_type="unknown" if is_starter else node_type,
                    node_id=self._allocate_node_id(session),
                    status="discovered",
                    token=token_string,
                    is_starter=is_starter,
                )
            elif is_starter:
                node.hardware_uid = hardware_uid
                node.token = token_string
                node.is_starter = True
                if node.node_type not in ("environment", "plant", "unknown"):
                    node.node_type = "unknown"
            elif node.is_starter or node.node_type in ("unknown", node_type):
                node.hardware_uid = hardware_uid
                node.token = token_string
                node.node_type = node_type
                node.is_starter = False
            else:
                node.hardware_uid = hardware_uid
                node.token = token_string
                node.node_type = node_type
                node.is_starter = False

            if (
                node.id is not None
                and previous_type in ("environment", "plant")
                and node_type != "unknown"
                and previous_type != node_type
            ):
                self._clear_links(session, node.id)
                logger.info(
                    "Node %s changed type %s -> %s; cleared old links",
                    hardware_uid,
                    previous_type,
                    node_type,
                )

            if node.node_id is None or node.node_id == 0:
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
                hardware_uid=node.hardware_uid,
                node_type=node.node_type,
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
            token_string = protocol.token_to_string(token)
            if node.token is not None:
                token_matches = node.token == token_string
            else:
                prefix = _prefix_for_node_type(node.node_type)
                expected_uid = (
                    prefix + token_string if prefix is not None else None
                )
                token_matches = expected_uid == node.hardware_uid
            if not token_matches:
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
        build_seq: int,
        protocol_version: int,
    ) -> int | None:
        now_ms = int(time.time() * 1000)
        with self._lock:
            node = self._nodes_by_can_id.get(node_id)
            if node is None or not node.is_active:
                logger.info("Ignoring VERSION from unknown CAN node %d", node_id)
                return None
            node.build_seq = build_seq
            node.protocol_version = protocol_version
            node.firmware_reported_at = now_ms
            if node.is_starter and build_seq > 0:
                node.is_starter = False
            node.dirty = True
            return node.id

    def record_starter_info(
        self,
        can_node_id: int,
        offset: int,
        total: int,
        chunk: bytes,
    ) -> int | None:
        if total < 1 or offset < 0 or offset >= total:
            return None
        with self._lock:
            node = self._nodes_by_can_id.get(can_node_id)
            if node is None or not node.is_active:
                logger.info(
                    "Ignoring STARTER_INFO from unknown CAN node %d", can_node_id
                )
                return None
            record_id = node.id
            state = self._starter_chunks.get(record_id)
            if state is None or state["total"] != total or offset == 0:
                state = {"total": total, "chunks": {}}
                self._starter_chunks[record_id] = state
            state["chunks"][offset] = bytes(chunk).rstrip(b"\x00")
            if len(state["chunks"]) < total:
                return record_id
            data = b"".join(
                state["chunks"].get(index, b"") for index in range(total)
            )
            del self._starter_chunks[record_id]
            board_id = data.decode("ascii", "ignore").strip("\x00").strip()
            if not board_id:
                return record_id
            node.board_id = board_id
            node.is_starter = True
            node.dirty = True
            starter_prefix = protocol.NODE_TYPE_PREFIXES[
                protocol.NODE_TYPE_STARTER
            ]
            if node.token:
                node.hardware_uid = starter_prefix + node.token

        try:
            with open_session(self._engine) as session:
                row = session.get(Node, record_id)
                if row is None or not row.is_active:
                    return None
                row.board_id = board_id
                row.is_starter = True
                if node.token:
                    row.hardware_uid = starter_prefix + node.token
                session.add(row)
                session.commit()
            logger.info(
                "Starter node %d reported board %s", can_node_id, board_id
            )
        except Exception:
            logger.exception(
                "Failed to persist board id %s for node %d", board_id, record_id
            )
        return record_id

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
