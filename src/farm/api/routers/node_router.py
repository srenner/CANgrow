import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

import can_control
import dashboard_live
import live_node_cache
from database import get_session
from shared import (
    Node,
    NodeCreate,
    NodeIdentifyResponse,
    NodePatch,
    NodePublic,
    NodeSetHeartbeatRequest,
    NodeSetHeartbeatResponse,
    NodeStatus,
    NodeType,
)
from shared.config import Settings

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


def _node_public(node: Node) -> dict:
    fields = NodePublic.model_validate(
        node.model_dump(include=set(NodePublic.model_fields))
    ).model_dump()
    return live_node_cache.apply(fields)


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
    return [_node_public(node) for node in session.exec(query.order_by(Node.id)).all()]


@router.get("/{id}", response_model=NodePublic, operation_id="getNode")
def get_node(
    *,
    session: Session = Depends(get_session),
    id: int,
    include_inactive: bool = False,
):
    return _node_public(_get_node(session, id, include_inactive=include_inactive))


@router.post("", response_model=NodePublic, operation_id="createNode")
def create_node(*, session: Session = Depends(get_session), node: NodeCreate):
    hardware_uid = node.hardware_uid.strip()
    if not hardware_uid:
        raise HTTPException(status_code=422, detail="hardware_uid cannot be blank")
    name = node.name.strip() if node.name else None

    db_node = Node(
        hardware_uid=hardware_uid,
        name=name or None,
        node_type=node.node_type,
        node_id=node.node_id,
        status=node.status,
        last_seen_at=node.last_seen_at,
    )
    session.add(db_node)
    session.commit()
    session.refresh(db_node)
    logger.info(
        "Created node %s (%s, hardware_uid=%s)",
        db_node.id,
        db_node.node_type,
        db_node.hardware_uid,
    )
    dashboard_live.notify_topics_changed({"nodes"})
    return _node_public(db_node)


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

    if "name" in updates:
        updates["name"] = updates["name"].strip() if updates["name"] else None
        if updates["name"] == "":
            updates["name"] = None

    for field, value in updates.items():
        setattr(db_node, field, value)
    session.add(db_node)
    session.commit()
    session.refresh(db_node)
    logger.info("Updated node %s", db_node.id)
    dashboard_live.notify_topics_changed({"nodes"})
    return _node_public(db_node)


@router.delete("/{id}", response_model=NodePublic, operation_id="deleteNode")
def delete_node(*, session: Session = Depends(get_session), id: int):
    db_node = _get_node(session, id)
    db_node.is_active = False
    session.add(db_node)
    session.commit()
    session.refresh(db_node)
    logger.info("Deleted node %s", db_node.id)
    dashboard_live.notify_topics_changed({"nodes"})
    return _node_public(db_node)


@router.post(
    "/{id}/identify",
    response_model=NodeIdentifyResponse,
    operation_id="identifyNode",
)
def identify_node(*, session: Session = Depends(get_session), id: int):
    db_node = _get_node(session, id)
    if db_node.node_id is None:
        raise HTTPException(status_code=409, detail="Node has no assigned CAN node Id")
    settings = Settings()
    try:
        response = can_control.send_can_control_request(
            settings.CAN_CONTROL_SOCKET,
            {"command": "identify", "node_id": db_node.node_id},
        )
    except (OSError, ValueError, RuntimeError) as exc:
        raise HTTPException(
            status_code=503, detail=f"CAN service unavailable: {exc}"
        )
    if not response.get("ok"):
        raise HTTPException(
            status_code=503,
            detail=str(response.get("error", "identify command failed")),
        )
    seq = response.get("seq")
    return NodeIdentifyResponse(
        ok=True,
        command=str(response.get("command", "identify")),
        node_id=db_node.node_id,
        seq=seq if isinstance(seq, int) else None,
    )


@router.post(
    "/{id}/heartbeat",
    response_model=NodeSetHeartbeatResponse,
    operation_id="setNodeHeartbeat",
)
def set_node_heartbeat(
    *,
    session: Session = Depends(get_session),
    id: int,
    heartbeat: NodeSetHeartbeatRequest,
):
    db_node = _get_node(session, id)
    if db_node.node_id is None:
        raise HTTPException(status_code=409, detail="Node has no assigned CAN node Id")
    settings = Settings()
    try:
        response = can_control.send_can_control_request(
            settings.CAN_CONTROL_SOCKET,
            {
                "command": "set-heartbeat",
                "node_id": db_node.node_id,
                "interval_ms": heartbeat.interval_ms,
            },
        )
    except (OSError, ValueError, RuntimeError) as exc:
        raise HTTPException(
            status_code=503, detail=f"CAN service unavailable: {exc}"
        )
    if not response.get("ok"):
        raise HTTPException(
            status_code=503,
            detail=str(response.get("error", "set-heartbeat command failed")),
        )
    seq = response.get("seq")
    interval_ms = response.get("interval_ms")
    return NodeSetHeartbeatResponse(
        ok=True,
        command=str(response.get("command", "set-heartbeat")),
        node_id=db_node.node_id,
        interval_ms=(
            interval_ms if isinstance(interval_ms, int) else heartbeat.interval_ms
        ),
        seq=seq if isinstance(seq, int) else None,
    )
