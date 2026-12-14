"""Per-node firehose intervals: list, read, set, clear.

A node with no row sends at the system default (`CANGROW_FIREHOSE_INTERVAL_MS`).
Clearing the row is how a node goes back to inheriting.
"""

import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from database import get_session
from shared.models.environment import Environment
from shared.models.node_rate import (
    ENVIRONMENT_KIND,
    NODE_KINDS,
    PLANT_KIND,
    NodeRate,
    NodeRatePublic,
    NodeRateUpsert,
)
from shared.models.plant import Plant
from shared.rates import validate_interval_ms

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/node-rate",
    tags=["node-rate"]
)


def _validate_kind(kind: str) -> str:
    if kind not in NODE_KINDS:
        raise HTTPException(
            status_code=422,
            detail=f"kind must be one of: {', '.join(NODE_KINDS)}",
        )
    return kind


def _get_node(session: Session, kind: str, node_id: int):
    """Return the referenced node, or 404 so a typo cannot create a dead row."""
    if kind == ENVIRONMENT_KIND:
        node = session.get(Environment, node_id)
    else:
        node = session.get(Plant, node_id)
    if node is None or not node.is_active:
        raise HTTPException(status_code=404, detail=f"{kind} {node_id} not found")
    return node


def _find_rate(session: Session, kind: str, node_id: int) -> NodeRate | None:
    return session.exec(
        select(NodeRate)
        .where(NodeRate.kind == kind)
        .where(NodeRate.node_id == node_id)
    ).first()


@router.get("", response_model=List[NodeRatePublic], operation_id="listNodeRates")
def read_node_rates(*, session: Session = Depends(get_session), kind: str | None = None):
    statement = select(NodeRate)
    if kind is not None:
        statement = statement.where(NodeRate.kind == _validate_kind(kind))
    return session.exec(
        statement.order_by(NodeRate.kind, NodeRate.node_id)
    ).all()


@router.get("/{kind}/{nodeId}", response_model=NodeRatePublic, operation_id="getNodeRate")
def read_node_rate(*, session: Session = Depends(get_session), kind: str, nodeId: int):
    rate = _find_rate(session, _validate_kind(kind), nodeId)
    if rate is None:
        raise HTTPException(status_code=404, detail="Node rate not set")
    return rate


@router.put("/{kind}/{nodeId}", response_model=NodeRatePublic, operation_id="setNodeRate")
def set_node_rate(
    *,
    session: Session = Depends(get_session),
    kind: str,
    nodeId: int,
    rate: NodeRateUpsert,
):
    kind = _validate_kind(kind)
    _get_node(session, kind, nodeId)
    try:
        interval_ms = validate_interval_ms(rate.interval_ms)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    db_rate = _find_rate(session, kind, nodeId)
    if db_rate is None:
        db_rate = NodeRate(kind=kind, node_id=nodeId, interval_ms=interval_ms)
    else:
        db_rate.interval_ms = interval_ms
    session.add(db_rate)
    session.commit()
    session.refresh(db_rate)
    logger.info("Set %s %s firehose interval to %d ms", kind, nodeId, interval_ms)
    return db_rate


@router.delete("/{kind}/{nodeId}", response_model=NodeRatePublic, operation_id="clearNodeRate")
def clear_node_rate(*, session: Session = Depends(get_session), kind: str, nodeId: int):
    rate = _find_rate(session, _validate_kind(kind), nodeId)
    if rate is None:
        raise HTTPException(status_code=404, detail="Node rate not set")
    cleared = NodeRatePublic.model_validate(rate)
    session.delete(rate)
    session.commit()
    logger.info("Cleared %s %s firehose interval", kind, nodeId)
    return cleared
