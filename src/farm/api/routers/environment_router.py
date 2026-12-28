from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select # todo - move to sqlmodel import?
from sqlmodel import Session
import dashboard_live
from database import get_session
from shared import (
    ActiveTargets,
    Crop,
    CropStage,
    CropStageBandPublic,
    Environment,
    EnvironmentCreate,
    EnvironmentPatch,
    EnvironmentPublic,
    EnvironmentStageSchedulePublic,
    ScheduleTargets,
)
from shared.crop_stages import (
    current_stage_entry,
    stage_active_targets,
    stage_bands,
)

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
    db_environment = Environment.model_validate(environment)
    session.add(db_environment)
    session.commit()
    session.refresh(db_environment)
    dashboard_live.notify_topics_changed({"environments"}, all_schedules=True)
    return db_environment
    
@router.patch("/{id}", response_model=EnvironmentPublic, operation_id="updateEnvironment")
def patch_environment(*, session: Session = Depends(get_session), id: int, environment: EnvironmentPatch):
    db_environment = session.get(Environment, id)
    if not db_environment:
        raise HTTPException(status_code=404, detail="Environment Not Found")
    update_data = environment.model_dump(exclude_unset=True)
    if (
        "primary_crop_id" in update_data
        and update_data["primary_crop_id"] is not None
    ):
        crop = session.get(Crop, update_data["primary_crop_id"])
        if crop is None or not crop.is_active:
            raise HTTPException(status_code=404, detail="Crop not found")
        if crop.environment_id != id:
            raise HTTPException(
                status_code=422,
                detail="Primary crop must belong to this environment",
            )
    for field, value in update_data.items():
        setattr(db_environment, field, value)
    session.add(db_environment)
    session.commit()
    session.refresh(db_environment)
    dashboard_live.notify_topics_changed({"environments"}, all_schedules=True)
    return db_environment


@router.get(
    "/{id}/schedule",
    response_model=EnvironmentStageSchedulePublic,
    operation_id="getEnvironmentActiveSchedule",
)
def get_environment_active_schedule(
    *, session: Session = Depends(get_session), id: int
):
    result = build_environment_schedule(session, id)
    if result is None:
        raise HTTPException(status_code=404, detail="Environment not found")
    return result


def build_environment_schedule(
    session: Session, id: int
) -> EnvironmentStageSchedulePublic | None:
    environment = session.get(Environment, id)
    if environment is None or not environment.is_active:
        return None

    result = EnvironmentStageSchedulePublic(
        environment_id=id,
        primary_crop_id=environment.primary_crop_id,
    )
    if environment.primary_crop_id is None:
        return result

    crop = session.get(Crop, environment.primary_crop_id)
    if crop is None or not crop.is_active or crop.environment_id != id:
        return result
    entry = current_stage_entry(session, crop.id or 0)
    if entry is None:
        return result
    stage = session.get(CropStage, entry.stage_id)
    if stage is None or not stage.is_active:
        return result

    bands = stage_bands(session, stage.id or 0)
    result.crop_stage_id = stage.id
    result.stage_name = stage.name
    result.targets = ScheduleTargets(
        target_temperature=stage.target_temperature,
        temperature_tolerance=stage.temperature_tolerance,
        target_humidity=stage.target_humidity,
        humidity_tolerance=stage.humidity_tolerance,
    )
    result.bands = [
        CropStageBandPublic.model_validate(band, from_attributes=True)
        for band in bands
    ]
    result.active = ActiveTargets(**stage_active_targets(stage, bands))
    return result
