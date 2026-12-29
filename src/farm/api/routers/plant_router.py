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
    PlantPatch,
    PlantPublic,
)
from shared.soil_moisture import moisture_percent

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


def _validate_moisture_range(
    minimum: float | None, maximum: float | None
) -> None:
    if minimum is not None and maximum is not None and maximum <= minimum:
        raise HTTPException(
            status_code=422,
            detail="soil_moisture_max must be greater than soil_moisture_min",
        )


def _validate_temperature_range(
    minimum: float | None, maximum: float | None
) -> None:
    if minimum is not None and maximum is not None and maximum <= minimum:
        raise HTTPException(
            status_code=422,
            detail="soil_temperature_max must be greater than soil_temperature_min",
        )


@router.patch("/{id}", response_model=PlantPublic, operation_id="updatePlant")
def update_plant(
    *,
    session: Session = Depends(get_session),
    id: int,
    plant: PlantPatch,
):
    db_plant = session.get(Plant, id)
    if db_plant is None or not db_plant.is_active:
        raise HTTPException(status_code=404, detail="Plant not found")

    updates = plant.model_dump(exclude_unset=True)
    if "name" in updates:
        if updates["name"] is None:
            raise HTTPException(status_code=422, detail="Plant name cannot be null")
        name = updates["name"].strip()
        if not name:
            raise HTTPException(status_code=422, detail="Plant name cannot be blank")
        updates["name"] = name

    _validate_moisture_range(
        updates.get("soil_moisture_min", db_plant.soil_moisture_min),
        updates.get("soil_moisture_max", db_plant.soil_moisture_max),
    )
    _validate_temperature_range(
        updates.get("soil_temperature_min", db_plant.soil_temperature_min),
        updates.get("soil_temperature_max", db_plant.soil_temperature_max),
    )

    for field, value in updates.items():
        setattr(db_plant, field, value)
    session.add(db_plant)
    session.commit()
    session.refresh(db_plant)
    dashboard_live.notify_topics_changed({"plants"})
    return db_plant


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
    ).scalars().all()
    return [
        PlantHistoryPublic(
            id=row.id,
            plant_id=row.plant_id,
            soil_moisture=row.soil_moisture,
            soil_moisture_percent=moisture_percent(row.soil_moisture),
            soil_temperature=row.soil_temperature,
            datetime=row.datetime,
        )
        for row in reversed(rows)
    ]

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

    _validate_moisture_range(plant.soil_moisture_min, plant.soil_moisture_max)
    _validate_temperature_range(plant.soil_temperature_min, plant.soil_temperature_max)
    db_plant = Plant.model_validate(plant)
    session.add(db_plant)
    session.commit()
    session.refresh(db_plant)
    dashboard_live.notify_topics_changed({"plants"})
    return db_plant
