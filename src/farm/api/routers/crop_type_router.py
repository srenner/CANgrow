import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from database import get_session
from shared import (
    ActiveTargets,
    Crop,
    CropStage,
    CropStageBand,
    CropStageBandPublic,
    CropStageCreate,
    CropStageHistory,
    CropStagePatch,
    CropStagePublic,
    CropStageSchedulePublic,
    CropStageScheduleUpdate,
    CropType,
    CropTypeCreate,
    CropTypePatch,
    CropTypePublic,
    ScheduleTargets,
)
from shared.crop_stages import ordered_stages, stage_active_targets, stage_bands
from shared.schedule import validate_bands

import dashboard_live

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["crop-type"],
)


def _notify_schedule_change() -> None:
    dashboard_live.notify_topics_changed(all_schedules=True)


def _get_type(session: Session, type_id: int) -> CropType:
    crop_type = session.exec(
        select(CropType)
        .where(CropType.id == type_id)
        .where(CropType.is_active == True)  # noqa: E712
    ).one_or_none()
    if crop_type is None:
        raise HTTPException(status_code=404, detail="Crop type not found")
    return crop_type


def _get_stage(session: Session, stage_id: int) -> CropStage:
    stage = session.exec(
        select(CropStage)
        .where(CropStage.id == stage_id)
        .where(CropStage.is_active == True)  # noqa: E712
    ).one_or_none()
    if stage is None:
        raise HTTPException(status_code=404, detail="Crop stage not found")
    return stage


def _validate_type_name(name: str | None) -> None:
    if name is not None and not name.strip():
        raise HTTPException(status_code=422, detail="Crop type name cannot be blank")


def _validate_stage_fields(
    *,
    name: str | None,
    duration_days: int | None,
    sort_order: int | None,
    temperature_tolerance: float | None,
    target_humidity: float | None,
    humidity_tolerance: float | None,
) -> None:
    if name is not None and not name.strip():
        raise HTTPException(status_code=422, detail="Stage name cannot be blank")
    if duration_days is not None and duration_days <= 0:
        raise HTTPException(status_code=422, detail="Stage duration must be greater than zero")
    if sort_order is not None and sort_order < 0:
        raise HTTPException(status_code=422, detail="Stage order cannot be negative")
    if temperature_tolerance is not None and temperature_tolerance < 0:
        raise HTTPException(status_code=422, detail="Temperature tolerance cannot be negative")
    if target_humidity is not None and not 0 <= target_humidity <= 100:
        raise HTTPException(status_code=422, detail="Target humidity must be between 0 and 100")
    if humidity_tolerance is not None and humidity_tolerance < 0:
        raise HTTPException(status_code=422, detail="Humidity tolerance cannot be negative")


def _stage_public(stage: CropStage) -> CropStagePublic:
    return CropStagePublic.model_validate(stage, from_attributes=True)


def _band_public(band: CropStageBand) -> CropStageBandPublic:
    return CropStageBandPublic.model_validate(band, from_attributes=True)


def _to_schedule(session: Session, stage: CropStage) -> CropStageSchedulePublic:
    bands = stage_bands(session, stage.id or 0)
    return CropStageSchedulePublic(
        crop_stage_id=stage.id or 0,
        targets=ScheduleTargets(
            target_temperature=stage.target_temperature,
            temperature_tolerance=stage.temperature_tolerance,
            target_humidity=stage.target_humidity,
            humidity_tolerance=stage.humidity_tolerance,
        ),
        bands=[_band_public(band) for band in bands],
        active=ActiveTargets(**stage_active_targets(stage, bands)),
    )


@router.get("/crop-type", response_model=List[CropTypePublic], operation_id="listCropTypes")
def list_crop_types(*, session: Session = Depends(get_session)):
    return session.exec(
        select(CropType)
        .where(CropType.is_active == True)  # noqa: E712
        .order_by(CropType.name, CropType.id)
    ).all()


@router.get("/crop-type/{id}", response_model=CropTypePublic, operation_id="getCropType")
def get_crop_type(*, session: Session = Depends(get_session), id: int):
    return _get_type(session, id)


@router.post("/crop-type", response_model=CropTypePublic, operation_id="createCropType")
def create_crop_type(*, session: Session = Depends(get_session), crop_type: CropTypeCreate):
    _validate_type_name(crop_type.name)
    db_type = CropType.model_validate(crop_type)
    db_type.name = crop_type.name.strip()
    session.add(db_type)
    session.commit()
    session.refresh(db_type)
    logger.info("Created crop type %s", db_type.id)
    _notify_schedule_change()
    return db_type


@router.patch("/crop-type/{id}", response_model=CropTypePublic, operation_id="updateCropType")
def update_crop_type(
    *, session: Session = Depends(get_session), id: int, crop_type: CropTypePatch
):
    db_type = _get_type(session, id)
    updates = crop_type.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] is None:
        raise HTTPException(status_code=422, detail="Crop type name cannot be null")
    _validate_type_name(updates.get("name"))

    for field, value in updates.items():
        if field == "name" and value is not None:
            value = value.strip()
        setattr(db_type, field, value)
    session.add(db_type)
    session.commit()
    session.refresh(db_type)
    _notify_schedule_change()
    return db_type


@router.delete("/crop-type/{id}", response_model=CropTypePublic, operation_id="deleteCropType")
def delete_crop_type(*, session: Session = Depends(get_session), id: int):
    db_type = _get_type(session, id)
    in_use = session.exec(
        select(Crop)
        .where(Crop.crop_type_id == id)
        .where(Crop.is_active == True)  # noqa: E712
    ).all()
    if in_use:
        raise HTTPException(
            status_code=409,
            detail=f"Crop type is used by {len(in_use)} crop(s); reassign them first.",
        )

    for stage in ordered_stages(session, id):
        stage.is_active = False
        session.add(stage)
    db_type.is_active = False
    session.add(db_type)
    session.commit()
    session.refresh(db_type)
    logger.info("Deleted crop type %s", db_type.id)
    _notify_schedule_change()
    return db_type


@router.get(
    "/crop-type/{id}/stages",
    response_model=List[CropStagePublic],
    operation_id="listCropStages",
)
def list_crop_stages(*, session: Session = Depends(get_session), id: int):
    _get_type(session, id)
    return [_stage_public(stage) for stage in ordered_stages(session, id)]


@router.post(
    "/crop-type/{id}/stages",
    response_model=CropStagePublic,
    operation_id="createCropStage",
)
def create_crop_stage(
    *, session: Session = Depends(get_session), id: int, stage: CropStageCreate
):
    _get_type(session, id)
    _validate_stage_fields(
        name=stage.name,
        duration_days=stage.duration_days,
        sort_order=stage.sort_order,
        temperature_tolerance=stage.temperature_tolerance,
        target_humidity=stage.target_humidity,
        humidity_tolerance=stage.humidity_tolerance,
    )

    sort_order = stage.sort_order
    if sort_order is None:
        existing = ordered_stages(session, id)
        sort_order = max((item.sort_order for item in existing), default=-1) + 1

    db_stage = CropStage(
        crop_type_id=id,
        name=stage.name.strip(),
        descr=stage.descr,
        sort_order=sort_order,
        duration_days=stage.duration_days,
        target_temperature=stage.target_temperature,
        temperature_tolerance=stage.temperature_tolerance,
        target_humidity=stage.target_humidity,
        humidity_tolerance=stage.humidity_tolerance,
    )
    session.add(db_stage)
    session.commit()
    session.refresh(db_stage)
    logger.info("Created stage %s in crop type %s", db_stage.id, id)
    _notify_schedule_change()
    return _stage_public(db_stage)


@router.patch("/crop-stage/{id}", response_model=CropStagePublic, operation_id="updateCropStage")
def update_crop_stage(
    *, session: Session = Depends(get_session), id: int, stage: CropStagePatch
):
    db_stage = _get_stage(session, id)
    updates = stage.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] is None:
        raise HTTPException(status_code=422, detail="Stage name cannot be null")
    _validate_stage_fields(
        name=updates.get("name"),
        duration_days=updates.get("duration_days", db_stage.duration_days),
        sort_order=updates.get("sort_order"),
        temperature_tolerance=updates.get(
            "temperature_tolerance", db_stage.temperature_tolerance
        ),
        target_humidity=updates.get("target_humidity", db_stage.target_humidity),
        humidity_tolerance=updates.get(
            "humidity_tolerance", db_stage.humidity_tolerance
        ),
    )

    for field, value in updates.items():
        if field == "name" and value is not None:
            value = value.strip()
        setattr(db_stage, field, value)
    session.add(db_stage)
    session.commit()
    session.refresh(db_stage)
    _notify_schedule_change()
    return _stage_public(db_stage)


@router.delete("/crop-stage/{id}", response_model=CropStagePublic, operation_id="deleteCropStage")
def delete_crop_stage(*, session: Session = Depends(get_session), id: int):
    db_stage = _get_stage(session, id)
    active = session.exec(
        select(CropStageHistory)
        .where(CropStageHistory.stage_id == id)
        .where(CropStageHistory.left_at.is_(None))
    ).all()
    if active:
        raise HTTPException(
            status_code=409,
            detail=f"Stage is current for {len(active)} crop(s); move them first.",
        )
    db_stage.is_active = False
    session.add(db_stage)
    session.commit()
    session.refresh(db_stage)
    _notify_schedule_change()
    return _stage_public(db_stage)


@router.get(
    "/crop-stage/{id}/schedule",
    response_model=CropStageSchedulePublic,
    operation_id="getCropStageSchedule",
)
def get_crop_stage_schedule(*, session: Session = Depends(get_session), id: int):
    stage = _get_stage(session, id)
    return _to_schedule(session, stage)


@router.put(
    "/crop-stage/{id}/schedule",
    response_model=CropStageSchedulePublic,
    operation_id="updateCropStageSchedule",
)
def update_crop_stage_schedule(
    *,
    session: Session = Depends(get_session),
    id: int,
    schedule: CropStageScheduleUpdate,
):
    stage = _get_stage(session, id)
    targets = schedule.targets

    errors: list[str] = []
    if targets.temperature_tolerance is not None and targets.temperature_tolerance < 0:
        errors.append("temperature tolerance cannot be negative")
    if targets.humidity_tolerance is not None and targets.humidity_tolerance < 0:
        errors.append("humidity tolerance cannot be negative")
    if targets.target_humidity is not None and not 0 <= targets.target_humidity <= 100:
        errors.append("target humidity must be between 0 and 100")

    candidate_bands = [
        CropStageBand(crop_stage_id=id, **band.model_dump())
        for band in schedule.bands
    ]
    errors.extend(validate_bands(candidate_bands))
    if errors:
        raise HTTPException(status_code=422, detail="; ".join(errors))

    stage.target_temperature = targets.target_temperature
    stage.temperature_tolerance = targets.temperature_tolerance
    stage.target_humidity = targets.target_humidity
    stage.humidity_tolerance = targets.humidity_tolerance
    session.add(stage)

    for band in stage_bands(session, id):
        band.is_active = False
        session.add(band)
    for band in candidate_bands:
        session.add(band)

    session.commit()
    session.refresh(stage)
    logger.info("Replaced schedule for stage %s with %d bands", id, len(candidate_bands))
    _notify_schedule_change()
    return _to_schedule(session, stage)
