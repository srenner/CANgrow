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
from shared.models.crop import Crop
from shared.models.crop_stage import CropStage, CropStageHistory
from shared.models.crop_type import CropType
from shared.models.environment import Environment
from shared.models.node import Node
from shared.models.plant import Plant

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
    primary_crop_name: str | None = None


@dataclass(frozen=True, slots=True)
class CropStageSeed:
    name: str
    sort_order: int
    descr: str = ""
    duration_days: int | None = None
    target_temperature: float | None = None
    temperature_tolerance: float | None = None
    target_humidity: float | None = None
    humidity_tolerance: float | None = None


@dataclass(frozen=True, slots=True)
class CropTypeSeed:
    name: str
    descr: str = ""
    stages: tuple[CropStageSeed, ...] = ()


@dataclass(frozen=True, slots=True)
class CropSeed:
    name: str
    crop_type_name: str
    descr: str = ""
    environment_name: str | None = None
    current_stage_name: str | None = None


@dataclass(frozen=True, slots=True)
class PlantSeed:
    name: str
    species: str
    node_uid: str | None = None
    environment_name: str | None = None
    crop_name: str | None = None
    auto_watering: bool = True
    sort_order: int = 0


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
        status="assigned",
    ),
    NodeSeed(
        hardware_uid="cangrow-plant-0002",
        node_type="plant",
        can_node_id=3,
    ),
    NodeSeed(
        hardware_uid="cangrow-plant-0003",
        node_type="plant",
        can_node_id=4,
    ),
    NodeSeed(
        hardware_uid="cangrow-plant-0004",
        node_type="plant",
        can_node_id=5,
    ),
    NodeSeed(
        hardware_uid="cangrow-plant-0005",
        node_type="plant",
        can_node_id=6,
    ),
    NodeSeed(
        hardware_uid="cangrow-plant-0006",
        node_type="plant",
        can_node_id=7,
    ),
    NodeSeed(
        hardware_uid="cangrow-plant-0007",
        node_type="plant",
        can_node_id=8,
    ),
    NodeSeed(
        hardware_uid="cangrow-env-0002",
        node_type="environment",
        can_node_id=9,
    ),
    NodeSeed(
        hardware_uid="cangrow-env-0003",
        node_type="environment",
        can_node_id=10,
    ),
)

SEED_ENVIRONMENTS: tuple[EnvironmentSeed, ...] = (
    EnvironmentSeed(
        name="Primary Tent",
        descr="Indoor grow tent",
        sort_order=1,
        node_uid="cangrow-env-0001",
        primary_crop_name="Winter 2026-2027",
    ),
)

SEED_CROP_TYPES: tuple[CropTypeSeed, ...] = (
    CropTypeSeed(
        name="Orange 43",
        stages=(
            CropStageSeed(
                name="Seedling",
                sort_order=0,
                target_temperature=25.0,
                temperature_tolerance=3.0,
                target_humidity=60.0,
                humidity_tolerance=5.0,
            ),
            CropStageSeed(
                name="Growth",
                sort_order=1,
                target_temperature=25.0,
                temperature_tolerance=3.0,
                target_humidity=60.0,
                humidity_tolerance=5.0,
            ),
            CropStageSeed(
                name="Flowering",
                sort_order=2,
                target_temperature=25.0,
                temperature_tolerance=3.0,
                target_humidity=60.0,
                humidity_tolerance=5.0,
            ),
        ),
    ),
)

SEED_CROPS: tuple[CropSeed, ...] = (
    CropSeed(
        name="Winter 2026-2027",
        crop_type_name="Orange 43",
        environment_name="Primary Tent",
        current_stage_name="Growth",
    ),
)

SEED_PLANTS: tuple[PlantSeed, ...] = (
    PlantSeed(
        name="Basil 1",
        species="Ocimum basilicum",
        node_uid="cangrow-plant-0001",
        crop_name="Winter 2026-2027",
        sort_order=0,
    ),
    PlantSeed(
        name="Basil 2",
        species="Ocimum basilicum",
        crop_name="Winter 2026-2027",
        sort_order=1,
    ),
    PlantSeed(
        name="Basil 3",
        species="Ocimum basilicum",
        crop_name="Winter 2026-2027",
        sort_order=2,
    ),
    PlantSeed(
        name="Basil 4",
        species="Ocimum basilicum",
        crop_name="Winter 2026-2027",
        sort_order=3,
    ),
    PlantSeed(
        name="Basil 5",
        species="Ocimum basilicum",
        crop_name="Winter 2026-2027",
        sort_order=4,
    ),
    PlantSeed(
        name="Basil 6",
        species="Ocimum basilicum",
        crop_name="Winter 2026-2027",
        sort_order=5,
    ),
)


def seed_database(engine: Engine) -> None:
    """Insert missing development seed rows; safe to run repeatedly."""
    with open_session(engine) as session:
        nodes, created_nodes = _seed_nodes(session)
        environments, created_environments = _seed_environments(session, nodes)
        crops, created_crops = _seed_crops(session, environments)
        _link_primary_crops(session, environments)
        created_plants = _seed_plants(session, nodes, environments, crops)
        session.commit()

    logger.info(
        "Seed complete: %d node(s) created, %d already present; "
        "%d environment(s) created, %d already present; "
        "%d crop(s) created, %d already present; "
        "%d plant(s) created, %d already present",
        created_nodes,
        len(SEED_NODES) - created_nodes,
        created_environments,
        len(SEED_ENVIRONMENTS) - created_environments,
        created_crops,
        len(SEED_CROPS) - created_crops,
        created_plants,
        len(SEED_PLANTS) - created_plants,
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


def _seed_environments(
    session: Session, nodes: dict[str, Node]
) -> tuple[dict[str, Environment], int]:
    environments: dict[str, Environment] = {}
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
            environments[seed.name] = existing
            continue
        environment = Environment(
            name=seed.name,
            descr=seed.descr,
            sort_order=seed.sort_order,
            node_id=node_id,
        )
        session.add(environment)
        session.flush()
        environments[seed.name] = environment
        created += 1
    return environments, created


def _seed_crops(
    session: Session, environments: dict[str, Environment]
) -> tuple[dict[str, Crop], int]:
    crop_types: dict[str, CropType] = {}
    for seed in SEED_CROP_TYPES:
        crop_type = session.exec(
            select(CropType).where(CropType.name == seed.name)
        ).first()
        if crop_type is None:
            crop_type = CropType(name=seed.name, descr=seed.descr)
            session.add(crop_type)
            session.flush()
        crop_types[seed.name] = crop_type
        for stage_seed in seed.stages:
            stage = session.exec(
                select(CropStage)
                .where(CropStage.crop_type_id == crop_type.id)
                .where(CropStage.name == stage_seed.name)
            ).first()
            if stage is None:
                session.add(
                    CropStage(
                        crop_type_id=crop_type.id,
                        name=stage_seed.name,
                        descr=stage_seed.descr,
                        sort_order=stage_seed.sort_order,
                        duration_days=stage_seed.duration_days,
                        target_temperature=stage_seed.target_temperature,
                        temperature_tolerance=stage_seed.temperature_tolerance,
                        target_humidity=stage_seed.target_humidity,
                        humidity_tolerance=stage_seed.humidity_tolerance,
                    )
                )
        session.flush()

    crops: dict[str, Crop] = {}
    created = 0
    for seed in SEED_CROPS:
        existing = session.exec(
            select(Crop).where(Crop.name == seed.name)
        ).first()
        if existing is not None:
            crops[seed.name] = existing
            continue
        environment = (
            environments.get(seed.environment_name)
            if seed.environment_name is not None
            else None
        )
        crop_type = crop_types.get(seed.crop_type_name)
        crop = Crop(
            name=seed.name,
            descr=seed.descr,
            environment_id=environment.id if environment is not None else None,
            crop_type_id=crop_type.id if crop_type is not None else None,
        )
        session.add(crop)
        session.flush()
        crops[seed.name] = crop
        created += 1

        if crop_type is not None and seed.current_stage_name is not None:
            stage = session.exec(
                select(CropStage)
                .where(CropStage.crop_type_id == crop_type.id)
                .where(CropStage.name == seed.current_stage_name)
            ).first()
            if stage is not None:
                session.add(
                    CropStageHistory(
                        crop_id=crop.id,
                        stage_id=stage.id,
                        reason="initial",
                    )
                )
    return crops, created


def _link_primary_crops(
    session: Session,
    environments: dict[str, Environment],
) -> None:
    for seed in SEED_ENVIRONMENTS:
        if seed.primary_crop_name is None:
            continue
        environment = environments.get(seed.name)
        if environment is None or environment.primary_crop_id is not None:
            continue
        crop = session.exec(
            select(Crop).where(Crop.name == seed.primary_crop_name)
        ).first()
        if crop is not None:
            environment.primary_crop_id = crop.id
            session.add(environment)


def _seed_plants(
    session: Session,
    nodes: dict[str, Node],
    environments: dict[str, Environment],
    crops: dict[str, Crop],
) -> int:
    created = 0
    for seed in SEED_PLANTS:
        existing = session.exec(
            select(Plant).where(Plant.name == seed.name)
        ).first()
        if existing is not None:
            continue
        node = nodes.get(seed.node_uid) if seed.node_uid is not None else None
        environment = (
            environments.get(seed.environment_name)
            if seed.environment_name is not None
            else None
        )
        crop = crops.get(seed.crop_name) if seed.crop_name is not None else None
        session.add(
            Plant(
                node_id=node.id if node is not None else None,
                species=seed.species,
                name=seed.name,
                environment_id=environment.id if environment is not None else None,
                crop_id=crop.id if crop is not None else None,
                auto_watering=seed.auto_watering,
                sort_order=seed.sort_order,
            )
        )
        created += 1
    return created
