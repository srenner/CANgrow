from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select
from database import get_session
from shared.models.environment import Environment
from shared.models.environment_history import EnvironmentHistory, EnvironmentHistoryCreate, EnvironmentHistoryPublic

router = APIRouter(
    prefix="/environment-history",
    tags=["environment-history"]
)

@router.get("/latest/{environmentId}", response_model=EnvironmentHistoryPublic, operation_id="getLatestEnvironmentHistory")
def get_latest_environment_history(*, environmentId: int, session: Session = Depends(get_session)):
    environment_history = session.exec(select(EnvironmentHistory)
                                       .where(EnvironmentHistory.environment_id == environmentId)
                                       .order_by(EnvironmentHistory.datetime.desc())
                                       .limit(1)).one_or_none()

    if not environment_history:
        raise HTTPException(status_code=404, detail="Environment history not found")
    return environment_history

@router.get(
    "/{environmentId}",
    response_model=List[EnvironmentHistoryPublic],
    operation_id="listEnvironmentHistory",
)
def list_environment_history(
    *,
    session: Session = Depends(get_session),
    environmentId: int,
    limit: int = Query(default=500, ge=1, le=5000),
):
    environment = session.get(Environment, environmentId)
    if environment is None or not environment.is_active:
        raise HTTPException(status_code=404, detail="Environment not found")
    rows = session.exec(
        select(EnvironmentHistory)
        .where(EnvironmentHistory.environment_id == environmentId)
        .order_by(EnvironmentHistory.datetime.desc())
        .limit(limit)
    ).all()
    return list(reversed(rows))

@router.post("", response_model=EnvironmentHistoryPublic, operation_id="createEnvironmentHistory")
def post_environment_history(*, session: Session = Depends(get_session), environment_history: EnvironmentHistoryCreate):
    db_environment_history = EnvironmentHistory.model_validate(environment_history)
    session.add(db_environment_history)
    session.commit()
    session.refresh(db_environment_history)
    return db_environment_history