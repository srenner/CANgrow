"""Database operations for CAN node provisioning and lookups."""

import logging
import time
from dataclasses import dataclass

from sqlalchemy import Engine
from sqlmodel import select

from cangrow_service.can import protocol
from shared.db import open_session
from shared.models.environment import Environment
from shared.models.node import Node
from shared.models.plant import Plant

logger = logging.getLogger(__name__)

LAST_SEEN_WRITE_INTERVAL_MS = 2_000


@dataclass(frozen=True, slots=True)
class HelloAdoption:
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


def _prefix_for_node_type(node_type: str) -> str | None:
    if node_type == "environment":
        return protocol.NODE_TYPE_PREFIXES[protocol.NODE_TYPE_ENV]
    if node_type == "plant":
        return protocol.NODE_TYPE_PREFIXES[protocol.NODE_TYPE_PLANT]
    return None


class NodeRegistry:
    """Reads and writes CAN node rows; no frame parsing or sink calls."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def adopt_hello(
        self,
        token: bytes,
        node_type_code: int,
        fw_version: int,
        protocol_version: int,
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
                hardware_uid=hardware_uid,
                node_type=node_type,
                node_id=node.node_id,
                status=node.status,
                created=created,
            )

        logger.info(
            "%s node %s as %s (node Id %d, status %s, fw %d, protocol %d)",
            "Adopted" if adoption.created else "Re-provisioned",
            adoption.hardware_uid,
            adoption.node_type,
            adoption.node_id,
            adoption.status,
            fw_version,
            protocol_version,
        )
        return adoption

    def record_presence(
        self,
        frame_name: str,
        token: bytes,
        assigned_id: int,
        status: int,
    ) -> None:
        now_ms = int(time.time() * 1000)
        with open_session(self._engine) as session:
            node = session.exec(
                select(Node).where(Node.node_id == assigned_id)
            ).first()
            if node is None or not node.is_active:
                logger.info(
                    "Ignoring %s from unknown CAN node %d", frame_name, assigned_id
                )
                return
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
                return
            if frame_name == "ASSIGN_ACK" and status != protocol.STATUS_OK:
                logger.warning(
                    "Node %d rejected assignment with status 0x%02X",
                    assigned_id,
                    status,
                )
            if self._touch_node(node, now_ms):
                session.add(node)
                session.commit()

    def record_telemetry_node(self, node_id: int) -> NodeSnapshot | None:
        """Update last-seen for an active node and return its current fields."""
        now_ms = int(time.time() * 1000)
        with open_session(self._engine) as session:
            node = session.exec(
                select(Node).where(
                    Node.node_id == node_id,
                    Node.is_active == True,  # noqa: E712
                )
            ).first()
            if node is None:
                return None
            snapshot = NodeSnapshot(
                id=node.id or node_id,
                hardware_uid=node.hardware_uid,
                node_type=node.node_type,
                node_id=node.node_id,
            )
            if self._touch_node(node, now_ms):
                session.add(node)
                session.commit()
            return snapshot

    def find_environment_id_for_node(self, node_id: int) -> int | None:
        with open_session(self._engine) as session:
            environment = session.exec(
                select(Environment).where(
                    Environment.node_id == node_id,
                    Environment.is_active == True,  # noqa: E712
                )
            ).first()
            return environment.id if environment is not None else None

    def find_plant_id_for_node(self, node_id: int) -> int | None:
        with open_session(self._engine) as session:
            plant = session.exec(
                select(Plant).where(
                    Plant.node_id == node_id,
                    Plant.is_active == True,  # noqa: E712
                )
            ).first()
            return plant.id if plant is not None else None

    def has_active_node(self, node_id: int) -> bool:
        with open_session(self._engine) as session:
            node = session.exec(
                select(Node).where(
                    Node.node_id == node_id,
                    Node.is_active == True,  # noqa: E712
                )
            ).first()
            return node is not None

    @staticmethod
    def _allocate_node_id(session) -> int:
        nodes = session.exec(select(Node).where(Node.node_id.is_not(None))).all()
        used = {node.node_id for node in nodes}
        for candidate in range(1, 0x10000):
            if candidate not in used:
                return candidate
        raise RuntimeError("no free node Ids")

    @staticmethod
    def _touch_node(node: Node, now_ms: int) -> bool:
        last = node.last_seen_at
        if last is not None and now_ms - last < LAST_SEEN_WRITE_INTERVAL_MS:
            return False
        node.last_seen_at = now_ms
        return True
