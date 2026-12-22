import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from database import get_session
from routers.node_links import node_is_linked, validate_plant_refs
from shared import (
    Environment,
    Node,
    NodeCreate,
    NodePatch,
    NodePublic,
    NodeStatus,
    NodeType,
    Plant,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/node",
    tags=["node"]
)


def _get_node(session: Session, node_id: int, include_inactive: bool = False) -> Node:
    node = session.get(Node, node_id)
    if node is None or (not include_inactive and not node.is_active):
        raise HTTPException(status_code=404, detail="Node not found")
    return node


def _check_unique(
    session: Session,
    *,
    hardware_uid: str | None,
    can_node_id: int | None,
    exclude_id: int | None = None,
) -> None:
    if hardware_uid is not None:
        query = select(Node).where(Node.hardware_uid == hardware_uid)
        if exclude_id is not None:
            query = query.where(Node.id != exclude_id)
        if session.exec(query).first() is not None:
            raise HTTPException(
                status_code=409,
                detail=f"hardware_uid '{hardware_uid}' is already registered",
            )
    if can_node_id is not None:
        query = select(Node).where(Node.can_node_id == can_node_id)
        if exclude_id is not None:
            query = query.where(Node.id != exclude_id)
        if session.exec(query).first() is not None:
            raise HTTPException(
                status_code=409,
                detail=f"can_node_id {can_node_id} is already assigned",
            )


@router.get("", response_model=List[NodePublic], operation_id="listNodes")
def list_nodes(
    *,
    session: Session = Depends(get_session),
    nodeType: NodeType | None = None,
    status: NodeStatus | None = None,
):
    query = select(Node).where(Node.is_active == True)  # noqa: E712
    if nodeType is not None:
        query = query.where(Node.node_type == nodeType)
    if status is not None:
        query = query.where(Node.status == status)
    return session.exec(query.order_by(Node.id)).all()


@router.get("/{id}", response_model=NodePublic, operation_id="getNode")
def get_node(
    *,
    session: Session = Depends(get_session),
    id: int,
    include_inactive: bool = False,
):
    return _get_node(session, id, include_inactive=include_inactive)


@router.post("", response_model=NodePublic, operation_id="createNode")
def create_node(*, session: Session = Depends(get_session), node: NodeCreate):
    hardware_uid = node.hardware_uid.strip()
    if not hardware_uid:
        raise HTTPException(status_code=422, detail="hardware_uid cannot be blank")

    if node.environment is not None and node.node_type != "environment":
        raise HTTPException(
            status_code=422,
            detail="Only environment nodes can create an environment",
        )
    if node.plant is not None and node.node_type != "plant":
        raise HTTPException(
            status_code=422,
            detail="Only plant nodes can create a plant",
        )
    if node.environment is not None and node.environment.node_id is not None:
        raise HTTPException(
            status_code=422,
            detail="Nested environment cannot set node_id",
        )
    if node.plant is not None:
        if node.plant.node_id is not None:
            raise HTTPException(
                status_code=422,
                detail="Nested plant cannot set node_id",
            )
        validate_plant_refs(
            session,
            crop_id=node.plant.crop_id,
            environment_id=node.plant.environment_id,
        )

    _check_unique(
        session,
        hardware_uid=hardware_uid,
        can_node_id=node.can_node_id,
    )

    db_node = Node(
        hardware_uid=hardware_uid,
        node_type=node.node_type,
        can_node_id=node.can_node_id,
        status=node.status,
        last_seen_at=node.last_seen_at,
    )
    session.add(db_node)
    session.flush()

    if node.environment is not None:
        db_environment = Environment.model_validate(node.environment)
        db_environment.node_id = db_node.id
        session.add(db_environment)
    if node.plant is not None:
        db_plant = Plant.model_validate(node.plant)
        db_plant.node_id = db_node.id
        session.add(db_plant)

    session.commit()
    session.refresh(db_node)
    logger.info(
        "Created node %s (%s, hardware_uid=%s)",
        db_node.id,
        db_node.node_type,
        db_node.hardware_uid,
    )
    return db_node


@router.patch("/{id}", response_model=NodePublic, operation_id="updateNode")
def update_node(
    *,
    session: Session = Depends(get_session),
    id: int,
    node: NodePatch,
):
    db_node = _get_node(session, id)
    updates = node.model_dump(exclude_unset=True)

    if "hardware_uid" in updates:
        if updates["hardware_uid"] is None:
            raise HTTPException(
                status_code=422, detail="hardware_uid cannot be null"
            )
        updates["hardware_uid"] = updates["hardware_uid"].strip()
        if not updates["hardware_uid"]:
            raise HTTPException(
                status_code=422, detail="hardware_uid cannot be blank"
            )

    if "node_type" in updates and updates["node_type"] != db_node.node_type:
        if node_is_linked(session, id):
            raise HTTPException(
                status_code=422,
                detail="Cannot change node_type while linked to an environment or plant",
            )

    _check_unique(
        session,
        hardware_uid=updates.get("hardware_uid"),
        can_node_id=updates.get("can_node_id"),
        exclude_id=id,
    )

    for field, value in updates.items():
        setattr(db_node, field, value)
    session.add(db_node)
    session.commit()
    session.refresh(db_node)
    logger.info("Updated node %s", db_node.id)
    return db_node


@router.delete("/{id}", response_model=NodePublic, operation_id="deleteNode")
def delete_node(*, session: Session = Depends(get_session), id: int):
    db_node = _get_node(session, id)
    db_node.is_active = False
    session.add(db_node)
    session.commit()
    session.refresh(db_node)
    logger.info("Deleted node %s", db_node.id)
    return db_node
