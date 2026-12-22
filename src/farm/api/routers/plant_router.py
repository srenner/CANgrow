from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlmodel import Session
from database import get_session
from routers.node_links import validate_node_link, validate_plant_refs
from shared import Plant, PlantCreate, PlantPublic

router = APIRouter(
    prefix="/plant",
    tags=["plant"]
)

@router.get("", response_model=List[PlantPublic], operation_id="listPlants")
def read_plants(*, session: Session = Depends(get_session)):
    plants = session.exec(select(Plant)
                          .where(Plant.is_active == True)).scalars().all()
    return plants

@router.post("", response_model=PlantPublic, operation_id="createPlant")
def create_plant(*, session: Session = Depends(get_session), plant: PlantCreate):
    validate_plant_refs(
        session,
        crop_id=plant.crop_id,
        environment_id=plant.environment_id,
    )
    validate_node_link(session, plant.node_id, "plant")

    db_plant = Plant.model_validate(plant)
    session.add(db_plant)
    session.commit()
    session.refresh(db_plant)
    return db_plant
