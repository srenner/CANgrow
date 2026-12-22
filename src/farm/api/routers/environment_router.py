from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select # todo - move to sqlmodel import?
from sqlmodel import Session
from database import get_session
from routers.node_links import validate_node_link
from shared import Environment, EnvironmentPublic, EnvironmentCreate, EnvironmentPatch

router = APIRouter(
    prefix="/environment",
    tags=["environment"]
)

@router.get("", response_model=List[EnvironmentPublic], operation_id="listEnvironments")
def get_environments(*, session: Session = Depends(get_session)):
    environments = session.exec(select(Environment)
                                .where(Environment.is_active == True)).scalars().all()
    return environments

@router.get("/{id}", response_model=EnvironmentPublic, operation_id="getEnvironment")
def get_environment(*, session: Session = Depends(get_session), id: int, include_inactive: bool = False):
    query = select(Environment).where(Environment.id == id)
    if not include_inactive:
        query = query.where(Environment.is_active == True)
    environment = session.exec(query).scalar_one_or_none()
    if environment is None:
        raise HTTPException(status_code=404)
    return environment

@router.post("", response_model=EnvironmentPublic, operation_id="createEnvironment")
def post_environment(*, session: Session = Depends(get_session), environment: EnvironmentCreate):
    validate_node_link(session, environment.node_id, "environment")
    db_environment = Environment.model_validate(environment)
    session.add(db_environment)
    session.commit()
    session.refresh(db_environment)
    return db_environment
    
@router.patch("/{id}", response_model=EnvironmentPublic, operation_id="updateEnvironment")
def patch_environment(*, session: Session = Depends(get_session), id: int, environment: EnvironmentPatch):
    db_environment = session.get(Environment, id)
    if not db_environment:
        raise HTTPException(status_code=404, detail="Environment Not Found")
    update_data = environment.model_dump(exclude_unset=True)
    if "node_id" in update_data:
        validate_node_link(
            session,
            update_data["node_id"],
            "environment",
            exclude_environment_id=id,
        )
    for field, value in update_data.items():
        setattr(db_environment, field, value)
    session.add(db_environment)
    session.commit()
    session.refresh(db_environment)
    return db_environment
