from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlmodel import Session
import dashboard_live
from database import get_session
from shared import (
    Crop,
    CropStage,
    CropStageHistory,
    Environment,
    Plant,
    PlantCreate,
    PlantHistory,
    PlantHistoryDay,
    PlantHistoryEvent,
    PlantHistoryPublic,
    PlantHistoryStageSummary,
    PlantHistorySummary,
    PlantPatch,
    PlantPublic,
)
from shared.soil_moisture import moisture_percent

GAP_THRESHOLD_MS = 5 * 60 * 1000
MAX_EVENTS = 50


@dataclass
class _DayBucket:
    samples: int = 0
    soil_moistures: list[float] = field(default_factory=list)
    soil_temperatures: list[float] = field(default_factory=list)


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

@router.get(
    "/{id}/summary",
    response_model=PlantHistorySummary,
    operation_id="getPlantHistorySummary",
)
def get_plant_history_summary(
    *,
    session: Session = Depends(get_session),
    id: int,
    days: int = Query(default=7, ge=1, le=31),
):
    plant = session.get(Plant, id)
    if plant is None or not plant.is_active:
        raise HTTPException(status_code=404, detail="Plant not found")

    today = datetime.now().astimezone().date()
    first_day = today - timedelta(days=days - 1)
    day_list = [first_day + timedelta(days=offset) for offset in range(days)]
    window_start = int(
        datetime.combine(first_day, time.min).astimezone().timestamp() * 1000
    )

    rows = session.exec(
        select(PlantHistory)
        .where(
            PlantHistory.plant_id == id,
            PlantHistory.datetime >= window_start,
        )
        .order_by(PlantHistory.datetime.asc())
    ).scalars().all()

    buckets: dict[date, _DayBucket] = {day: _DayBucket() for day in day_list}
    events: list[PlantHistoryEvent] = []
    previous: PlantHistory | None = None

    for row in rows:
        bucket = buckets.get(datetime.fromtimestamp(row.datetime / 1000).date())
        if bucket is not None:
            bucket.samples += 1
            if row.soil_moisture is not None:
                bucket.soil_moistures.append(row.soil_moisture)
            if row.soil_temperature is not None:
                bucket.soil_temperatures.append(row.soil_temperature)

        if previous is not None:
            gap_ms = row.datetime - previous.datetime
            if gap_ms > GAP_THRESHOLD_MS:
                missing_minutes = max(1, round(gap_ms / 60_000) - 1)
                events.append(
                    PlantHistoryEvent(
                        datetime=previous.datetime,
                        kind="data_gap",
                        value=missing_minutes,
                    )
                )
        previous = row

    def average(values: list[float]) -> float | None:
        return sum(values) / len(values) if values else None

    summary_days: list[PlantHistoryDay] = []
    for day in day_list:
        bucket = buckets[day]
        summary_days.append(
            PlantHistoryDay(
                day_start=int(
                    datetime.combine(day, time.min).astimezone().timestamp() * 1000
                ),
                sample_minutes=bucket.samples,
                soil_moisture_min=(
                    min(bucket.soil_moistures) if bucket.soil_moistures else None
                ),
                soil_moisture_avg=average(bucket.soil_moistures),
                soil_moisture_max=(
                    max(bucket.soil_moistures) if bucket.soil_moistures else None
                ),
                soil_temperature_min=(
                    min(bucket.soil_temperatures) if bucket.soil_temperatures else None
                ),
                soil_temperature_avg=average(bucket.soil_temperatures),
                soil_temperature_max=(
                    max(bucket.soil_temperatures) if bucket.soil_temperatures else None
                ),
            )
        )

    stage_summaries: list[PlantHistoryStageSummary] = []
    if plant.crop_id is not None:
        stage_entries = session.exec(
            select(CropStageHistory)
            .where(CropStageHistory.crop_id == plant.crop_id)
            .order_by(CropStageHistory.entered_at.asc())
        ).scalars().all()
        for entry in stage_entries:
            query = select(
                func.count(PlantHistory.id),
                func.min(PlantHistory.soil_moisture),
                func.avg(PlantHistory.soil_moisture),
                func.max(PlantHistory.soil_moisture),
                func.min(PlantHistory.soil_temperature),
                func.avg(PlantHistory.soil_temperature),
                func.max(PlantHistory.soil_temperature),
            ).where(
                PlantHistory.plant_id == id,
                PlantHistory.datetime >= entry.entered_at,
            )
            if entry.left_at is not None:
                query = query.where(PlantHistory.datetime < entry.left_at)
            (
                sample_minutes,
                moisture_min,
                moisture_avg,
                moisture_max,
                temperature_min,
                temperature_avg,
                temperature_max,
            ) = session.exec(query).one()
            stage = session.get(CropStage, entry.stage_id)
            stage_summaries.append(
                PlantHistoryStageSummary(
                    id=entry.id or 0,
                    stage_name=stage.name if stage else None,
                    entered_at=entry.entered_at,
                    left_at=entry.left_at,
                    sample_minutes=sample_minutes,
                    soil_moisture_min=moisture_min,
                    soil_moisture_avg=moisture_avg,
                    soil_moisture_max=moisture_max,
                    soil_temperature_min=temperature_min,
                    soil_temperature_avg=temperature_avg,
                    soil_temperature_max=temperature_max,
                )
            )

    events.sort(key=lambda event: event.datetime, reverse=True)
    return PlantHistorySummary(
        days=summary_days,
        events=events[:MAX_EVENTS],
        stages=stage_summaries,
    )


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
