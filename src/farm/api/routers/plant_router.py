from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlmodel import Session
import dashboard_live
from database import get_session
from shared import (
    Crop,
    Environment,
    Plant,
    PlantCreate,
    PlantHistory,
    PlantHistoryPublic,
    PlantPublic,
)

router = APIRouter(
    prefix="/plant",
    tags=["plant"]
)

@router.get("", response_model=List[PlantPublic], operation_id="listPlants")
def read_plants(*, session: Session = Depends(get_session)):
    plants = session.exec(select(Plant)
                          .where(Plant.is_active == True)).scalars().all()
    return plants


@router.get("/{id}", response_model=PlantPublic, operation_id="getPlant")
def get_plant(*, session: Session = Depends(get_session), id: int):
    plant = session.get(Plant, id)
    if plant is None or not plant.is_active:
        raise HTTPException(status_code=404, detail="Plant not found")
    return plant


@router.get(
    "/{id}/history",
    response_model=List[PlantHistoryPublic],
    operation_id="listPlantHistory",
)
def list_plant_history(
    *,
    session: Session = Depends(get_session),
    id: int,
    limit: int = Query(default=500, ge=1, le=5000),
):
    plant = session.get(Plant, id)
    if plant is None or not plant.is_active:
        raise HTTPException(status_code=404, detail="Plant not found")
    rows = session.exec(
        select(PlantHistory)
        .where(PlantHistory.plant_id == id)
        .order_by(PlantHistory.datetime.desc())
        .limit(limit)
    ).all()
    return list(reversed(rows))

@router.post("", response_model=PlantPublic, operation_id="createPlant")
def create_plant(*, session: Session = Depends(get_session), plant: PlantCreate):
    if plant.crop_id is not None and plant.environment_id is not None:
        raise HTTPException(
            status_code=422,
            detail="A plant cannot belong to both a crop and an environment",
        )

    if plant.crop_id is not None:
        crop = session.get(Crop, plant.crop_id)
        if crop is None or not crop.is_active:
            raise HTTPException(status_code=404, detail="Crop not found")
    elif plant.environment_id is not None:
        environment = session.get(Environment, plant.environment_id)
        if environment is None or not environment.is_active:
            raise HTTPException(status_code=404, detail="Environment not found")

    db_plant = Plant.model_validate(plant)
    session.add(db_plant)
    session.commit()
    session.refresh(db_plant)
    dashboard_live.notify_topics_changed({"plants"})
    return db_plant
