from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlmodel import Session
from database import get_session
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
    db_plant = Plant.model_validate(plant)
    session.add(db_plant)
    session.commit()
    session.refresh(db_plant)
    return db_plant
