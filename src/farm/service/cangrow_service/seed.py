"""Idempotent development seed data for the service-owned database.

Run with ``uv run python service.py --seed-db`` from the service directory.
Rows are matched by stable names and only inserted when absent, so repeated
runs do not create duplicates. Keep seed entries in this module so they can
grow with the models without maintaining raw SQL.
"""

from dataclasses import dataclass
import logging

from sqlalchemy import Engine
from sqlmodel import Session, select

from shared.db import open_session
from shared.models.environment import Environment
from shared.models.node import Node

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class NodeSeed:
    hardware_uid: str
    node_type: str
    can_node_id: int
    status: str = "discovered"


@dataclass(frozen=True, slots=True)
class EnvironmentSeed:
    name: str
    descr: str = ""
    sort_order: int = 0
    node_uid: str | None = None


SEED_NODES: tuple[NodeSeed, ...] = (
    NodeSeed(
        hardware_uid="cangrow-env-0001",
        node_type="environment",
        can_node_id=1,
        status="assigned",
    ),
    NodeSeed(
        hardware_uid="cangrow-plant-0001",
        node_type="plant",
        can_node_id=2,
    ),
)

SEED_ENVIRONMENTS: tuple[EnvironmentSeed, ...] = (
    EnvironmentSeed(
        name="Primary Tent",
        descr="Indoor grow tent",
        sort_order=1,
        node_uid="cangrow-env-0001",
    ),
)


def seed_database(engine: Engine) -> None:
    """Insert missing development seed rows; safe to run repeatedly."""
    with open_session(engine) as session:
        nodes, created_nodes = _seed_nodes(session)
        created_environments = _seed_environments(session, nodes)
        session.commit()

    logger.info(
        "Seed complete: %d node(s) created, %d already present; "
        "%d environment(s) created, %d already present",
        created_nodes,
        len(SEED_NODES) - created_nodes,
        created_environments,
        len(SEED_ENVIRONMENTS) - created_environments,
    )


def _seed_nodes(session: Session) -> tuple[dict[str, Node], int]:
    nodes: dict[str, Node] = {}
    created = 0
    for seed in SEED_NODES:
        existing = session.exec(
            select(Node).where(Node.hardware_uid == seed.hardware_uid)
        ).first()
        if existing is None:
            existing = Node(
                hardware_uid=seed.hardware_uid,
                node_type=seed.node_type,
                can_node_id=seed.can_node_id,
                status=seed.status,
            )
            session.add(existing)
            session.flush()
            created += 1
        nodes[seed.hardware_uid] = existing
    return nodes, created


def _seed_environments(session: Session, nodes: dict[str, Node]) -> int:
    created = 0
    for seed in SEED_ENVIRONMENTS:
        node = nodes.get(seed.node_uid) if seed.node_uid is not None else None
        node_id = node.id if node is not None else None
        existing = session.exec(
            select(Environment).where(Environment.name == seed.name)
        ).first()
        if existing is not None:
            if existing.node_id is None and node_id is not None:
                existing.node_id = node_id
                session.add(existing)
            continue
        session.add(
            Environment(
                name=seed.name,
                descr=seed.descr,
                sort_order=seed.sort_order,
                node_id=node_id,
            )
        )
        created += 1
    return created
