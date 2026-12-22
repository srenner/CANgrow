from fastapi import HTTPException
from sqlmodel import Session, select

from shared import Crop, Environment, Node, Plant


def _linked_environment_id(
    session: Session,
    node_id: int,
    exclude_environment_id: int | None = None,
) -> int | None:
    query = (
        select(Environment.id)
        .where(Environment.node_id == node_id)
        .where(Environment.is_active == True)  # noqa: E712
    )
    if exclude_environment_id is not None:
        query = query.where(Environment.id != exclude_environment_id)
    return session.exec(query).first()


def _linked_plant_id(
    session: Session,
    node_id: int,
    exclude_plant_id: int | None = None,
) -> int | None:
    query = (
        select(Plant.id)
        .where(Plant.node_id == node_id)
        .where(Plant.is_active == True)  # noqa: E712
    )
    if exclude_plant_id is not None:
        query = query.where(Plant.id != exclude_plant_id)
    return session.exec(query).first()


def node_is_linked(
    session: Session,
    node_id: int,
    *,
    exclude_environment_id: int | None = None,
    exclude_plant_id: int | None = None,
) -> bool:
    return (
        _linked_environment_id(session, node_id, exclude_environment_id) is not None
        or _linked_plant_id(session, node_id, exclude_plant_id) is not None
    )


def validate_node_link(
    session: Session,
    node_id: int | None,
    node_type: str,
    *,
    exclude_environment_id: int | None = None,
    exclude_plant_id: int | None = None,
) -> None:
    if node_id is None:
        return
    node = session.get(Node, node_id)
    if node is None or not node.is_active:
        raise HTTPException(status_code=404, detail="Node not found")
    if node.node_type != node_type:
        raise HTTPException(
            status_code=422,
            detail=f"Node {node_id} is a {node.node_type} node, not {node_type}",
        )
    environment_id = _linked_environment_id(
        session, node_id, exclude_environment_id
    )
    if environment_id is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Node {node_id} is already linked to environment {environment_id}",
        )
    plant_id = _linked_plant_id(session, node_id, exclude_plant_id)
    if plant_id is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Node {node_id} is already linked to plant {plant_id}",
        )


def validate_plant_refs(
    session: Session,
    *,
    crop_id: int | None,
    environment_id: int | None,
) -> None:
    if crop_id is not None and environment_id is not None:
        raise HTTPException(
            status_code=422,
            detail="A plant cannot belong to both a crop and an environment",
        )
    if crop_id is not None:
        crop = session.get(Crop, crop_id)
        if crop is None or not crop.is_active:
            raise HTTPException(status_code=404, detail="Crop not found")
    elif environment_id is not None:
        environment = session.get(Environment, environment_id)
        if environment is None or not environment.is_active:
            raise HTTPException(status_code=404, detail="Environment not found")
