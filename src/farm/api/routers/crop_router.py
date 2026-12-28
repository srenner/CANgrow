import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

import dashboard_live
from database import get_session
from shared import (
    Crop,
    CropPatch,
    CropCreate,
    CropPlantAssignment,
    CropPlantAssignmentResult,
    CropPublic,
    CropStage,
    CropStageDelay,
    CropStageHistory,
    CropStageHistoryPublic,
    CropStageMove,
    CropType,
    Environment,
    Plant,
    PlantMove,
    PlantPublic,
)
from shared.crop_stages import (
    MOVE_REASONS,
    REASON_INITIAL,
    current_stage_entry,
    delay_current_stage,
    move_crop_to_stage,
    next_stage_for,
    now_ms,
    open_stage,
    ordered_stages,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/crop",
    tags=["crop"]
)


def _notify_crop_change() -> None:
    dashboard_live.notify_topics_changed(
        {"crops", "plants", "environments"}, all_schedules=True
    )


def _get_crop(session: Session, crop_id: int) -> Crop:
    crop = session.exec(
        select(Crop)
        .where(Crop.id == crop_id)
        .where(Crop.is_active == True)  # noqa: E712
    ).one_or_none()
    if crop is None:
        raise HTTPException(status_code=404, detail="Crop not found")
    return crop


def _validate_environment(session: Session, environment_id: int | None) -> None:
    if environment_id is None:
        return
    environment = session.exec(
        select(Environment)
        .where(Environment.id == environment_id)
        .where(Environment.is_active == True)  # noqa: E712
    ).one_or_none()
    if environment is None:
        raise HTTPException(status_code=404, detail="Environment not found")


def _validate_fields(
    *,
    name: str | None,
    start_date: int | None,
    end_date: int | None,
) -> None:
    if name is not None and not name.strip():
        raise HTTPException(status_code=422, detail="Crop name cannot be blank")
    if start_date is not None and end_date is not None and end_date < start_date:
        raise HTTPException(status_code=422, detail="Crop end date cannot precede its start date")


def _get_crop_type(session: Session, type_id: int) -> CropType:
    crop_type = session.exec(
        select(CropType)
        .where(CropType.id == type_id)
        .where(CropType.is_active == True)  # noqa: E712
    ).one_or_none()
    if crop_type is None:
        raise HTTPException(status_code=404, detail="Crop type not found")
    return crop_type


def _get_stage_for_type(
    session: Session, stage_id: int, crop_type_id: int
) -> CropStage:
    stage = session.exec(
        select(CropStage)
        .where(CropStage.id == stage_id)
        .where(CropStage.crop_type_id == crop_type_id)
        .where(CropStage.is_active == True)  # noqa: E712
    ).one_or_none()
    if stage is None:
        raise HTTPException(status_code=404, detail="Crop stage not found")
    return stage


def _history_public(
    session: Session, entry: CropStageHistory
) -> CropStageHistoryPublic:
    stage = session.get(CropStage, entry.stage_id)
    return CropStageHistoryPublic(
        id=entry.id or 0,
        crop_id=entry.crop_id,
        stage_id=entry.stage_id,
        stage_name=stage.name if stage else None,
        entered_at=entry.entered_at,
        left_at=entry.left_at,
        planned_end_at=entry.planned_end_at,
        reason=entry.reason,
    )


def _initial_stage(
    session: Session, crop_type_id: int, stage_id: int | None
) -> CropStage | None:
    if stage_id is not None:
        return _get_stage_for_type(session, stage_id, crop_type_id)
    stages = ordered_stages(session, crop_type_id)
    return stages[0] if stages else None


def _clear_primary_crop(session: Session, crop: Crop) -> None:
    environment = session.exec(
        select(Environment).where(Environment.primary_crop_id == crop.id)
    ).first()
    if environment is not None:
        environment.primary_crop_id = None
        session.add(environment)


def _crop_plants(session: Session, crop_id: int) -> List[Plant]:
    return list(
        session.exec(
            select(Plant)
            .where(Plant.crop_id == crop_id)
            .where(Plant.is_active == True)  # noqa: E712
            .order_by(Plant.sort_order, Plant.id)
        ).all()
    )


@router.get("", response_model=List[CropPublic], operation_id="listCrops")
def list_crops(
    *,
    session: Session = Depends(get_session),
    environmentId: int | None = None,
):
    query = select(Crop).where(Crop.is_active == True)  # noqa: E712
    if environmentId is not None:
        query = query.where(Crop.environment_id == environmentId)
    return session.exec(query.order_by(Crop.id)).all()


@router.get("/{id}", response_model=CropPublic, operation_id="getCrop")
def get_crop(*, session: Session = Depends(get_session), id: int):
    return _get_crop(session, id)


@router.post("", response_model=CropPublic, operation_id="createCrop")
def create_crop(*, session: Session = Depends(get_session), crop: CropCreate):
    _validate_fields(
        name=crop.name,
        start_date=crop.start_date,
        end_date=crop.end_date,
    )
    _validate_environment(session, crop.environment_id)
    if crop.crop_type_id is not None:
        _get_crop_type(session, crop.crop_type_id)
    elif crop.stage_id is not None:
        raise HTTPException(
            status_code=422, detail="A stage requires a crop type"
        )

    initial_stage: CropStage | None = None
    if crop.crop_type_id is not None:
        initial_stage = _initial_stage(session, crop.crop_type_id, crop.stage_id)

    data = crop.model_dump(exclude={"stage_id"})
    db_crop = Crop.model_validate(data)
    db_crop.name = crop.name.strip()
    session.add(db_crop)
    session.flush()

    if initial_stage is not None:
        entered_at = crop.start_date if crop.start_date is not None else now_ms()
        open_stage(
            session,
            crop_id=db_crop.id or 0,
            stage=initial_stage,
            entered_at=entered_at,
            reason=REASON_INITIAL,
        )

    session.commit()
    session.refresh(db_crop)
    logger.info(
        "Created crop %s in environment %s (type %s, stage %s)",
        db_crop.id,
        db_crop.environment_id,
        db_crop.crop_type_id,
        initial_stage.id if initial_stage else None,
    )
    _notify_crop_change()
    return db_crop


@router.patch("/{id}", response_model=CropPublic, operation_id="updateCrop")
def update_crop(
    *,
    session: Session = Depends(get_session),
    id: int,
    crop: CropPatch,
):
    db_crop = _get_crop(session, id)
    updates = crop.model_dump(exclude_unset=True)

    if "name" in updates and updates["name"] is None:
        raise HTTPException(status_code=422, detail="Crop name cannot be null")

    _validate_fields(
        name=updates.get("name"),
        start_date=updates.get("start_date", db_crop.start_date),
        end_date=updates.get("end_date", db_crop.end_date),
    )

    if (
        "environment_id" in updates
        and updates["environment_id"] != db_crop.environment_id
    ):
        _validate_environment(session, updates["environment_id"])
        _clear_primary_crop(session, db_crop)

    new_stage: CropStage | None = None
    if (
        "crop_type_id" in updates
        and updates["crop_type_id"] != db_crop.crop_type_id
    ):
        if db_crop.crop_type_id is not None:
            has_history = session.exec(
                select(CropStageHistory)
                .where(CropStageHistory.crop_id == db_crop.id)
                .limit(1)
            ).first()
            if has_history is not None:
                raise HTTPException(
                    status_code=409,
                    detail="Crop type cannot change after a crop has stage history",
                )
        if updates["crop_type_id"] is not None:
            _get_crop_type(session, updates["crop_type_id"])
            stages = ordered_stages(session, updates["crop_type_id"])
            new_stage = stages[0] if stages else None

    for field, value in updates.items():
        if field == "name" and value is not None:
            value = value.strip()
        setattr(db_crop, field, value)
    session.add(db_crop)

    if new_stage is not None:
        session.flush()
        open_stage(
            session,
            crop_id=db_crop.id or 0,
            stage=new_stage,
            entered_at=now_ms(),
            reason=REASON_INITIAL,
        )

    session.commit()
    session.refresh(db_crop)
    logger.info(
        "Updated crop %s (environment %s)", db_crop.id, db_crop.environment_id
    )
    _notify_crop_change()
    return db_crop


@router.delete("/{id}", response_model=CropPublic, operation_id="deleteCrop")
def delete_crop(
    *,
    session: Session = Depends(get_session),
    id: int,
    deletePlants: bool = False,
):
    db_crop = _get_crop(session, id)
    plants = _crop_plants(session, id)

    current = current_stage_entry(session, id)
    if current is not None:
        current.left_at = now_ms()
        session.add(current)
    _clear_primary_crop(session, db_crop)

    for plant in plants:
        if deletePlants:
            plant.is_active = False
        else:
            plant.crop_id = None
        session.add(plant)

    db_crop.is_active = False
    session.add(db_crop)
    session.commit()
    session.refresh(db_crop)
    logger.info(
        "Deleted crop %s (%d plants, deletePlants=%s)",
        db_crop.id,
        len(plants),
        deletePlants,
    )
    _notify_crop_change()
    return db_crop


@router.get("/{id}/plants", response_model=List[PlantPublic], operation_id="listCropPlants")
def list_crop_plants(*, session: Session = Depends(get_session), id: int):
    _get_crop(session, id)
    return _crop_plants(session, id)


@router.post(
    "/{id}/plants",
    response_model=CropPlantAssignmentResult,
    operation_id="assignPlantsToCrop",
)
def assign_plants_to_crop(
    *,
    session: Session = Depends(get_session),
    id: int,
    assignment: CropPlantAssignment,
):
    db_crop = _get_crop(session, id)

    plant_ids = list(dict.fromkeys(assignment.plant_ids))
    if not plant_ids:
        return CropPlantAssignmentResult(assigned=[], moved=[])

    plants = list(
        session.exec(
            select(Plant)
            .where(Plant.id.in_(plant_ids))
            .where(Plant.is_active == True)  # noqa: E712
        ).all()
    )
    found_ids = {plant.id for plant in plants}
    missing_ids = [plant_id for plant_id in plant_ids if plant_id not in found_ids]
    if missing_ids:
        raise HTTPException(
            status_code=404,
            detail=f"Plants not found: {', '.join(str(pid) for pid in missing_ids)}",
        )

    moved: list[PlantMove] = []
    for plant in plants:
        previous_crop_id = plant.crop_id
        previous_environment_id = plant.environment_id

        crop_changed = (
            previous_crop_id is not None and previous_crop_id != db_crop.id
        )
        environment_cleared = previous_environment_id is not None

        if crop_changed or environment_cleared:
            previous_crop = (
                session.get(Crop, previous_crop_id)
                if previous_crop_id is not None
                else None
            )
            moved.append(
                PlantMove(
                    plant_id=plant.id or 0,
                    previous_crop_id=previous_crop_id,
                    previous_crop_name=previous_crop.name if previous_crop else None,
                    previous_environment_id=previous_environment_id,
                )
            )

        plant.crop_id = db_crop.id
        plant.environment_id = None
        session.add(plant)

    session.commit()
    for plant in plants:
        session.refresh(plant)

    logger.info(
        "Assigned %d plants to crop %s (%d moved)", len(plants), db_crop.id, len(moved)
    )
    dashboard_live.notify_topics_changed({"plants"})
    return CropPlantAssignmentResult(
        assigned=[PlantPublic.model_validate(plant, from_attributes=True) for plant in plants],
        moved=moved,
    )


@router.delete(
    "/{id}/plants/{plantId}",
    response_model=PlantPublic,
    operation_id="removePlantFromCrop",
)
def remove_plant_from_crop(
    *,
    session: Session = Depends(get_session),
    id: int,
    plantId: int,
):
    _get_crop(session, id)

    plant = session.exec(
        select(Plant)
        .where(Plant.id == plantId)
        .where(Plant.crop_id == id)
        .where(Plant.is_active == True)  # noqa: E712
    ).one_or_none()
    if plant is None:
        raise HTTPException(status_code=404, detail="Plant not found in crop")

    plant.crop_id = None
    session.add(plant)
    session.commit()
    session.refresh(plant)
    logger.info("Removed plant %s from crop %s", plantId, id)
    dashboard_live.notify_topics_changed({"plants"})
    return plant


@router.get(
    "/{id}/stages",
    response_model=List[CropStageHistoryPublic],
    operation_id="listCropStageHistory",
)
def list_crop_stage_history(*, session: Session = Depends(get_session), id: int):
    _get_crop(session, id)
    entries = session.exec(
        select(CropStageHistory)
        .where(CropStageHistory.crop_id == id)
        .order_by(CropStageHistory.entered_at, CropStageHistory.id)
    ).all()
    return [_history_public(session, entry) for entry in entries]


@router.post(
    "/{id}/stage",
    response_model=CropStageHistoryPublic,
    operation_id="moveCropToStage",
)
def move_crop_stage(
    *, session: Session = Depends(get_session), id: int, move: CropStageMove
):
    db_crop = _get_crop(session, id)
    if db_crop.crop_type_id is None:
        raise HTTPException(status_code=409, detail="Crop has no crop type")
    if move.reason not in MOVE_REASONS:
        raise HTTPException(
            status_code=422,
            detail=f"Reason must be one of: {', '.join(MOVE_REASONS)}",
        )
    stage = _get_stage_for_type(session, move.stage_id, db_crop.crop_type_id)

    entry = move_crop_to_stage(
        session,
        crop=db_crop,
        stage=stage,
        at_ms=now_ms(),
        reason=move.reason,
    )
    session.commit()
    session.refresh(entry)
    logger.info("Moved crop %s to stage %s (%s)", id, stage.id, move.reason)
    dashboard_live.notify_topics_changed(all_schedules=True)
    return _history_public(session, entry)


@router.post(
    "/{id}/delay",
    response_model=CropStageHistoryPublic,
    operation_id="delayCropStage",
)
def delay_crop_stage(
    *, session: Session = Depends(get_session), id: int, delay: CropStageDelay
):
    if delay.days <= 0:
        raise HTTPException(status_code=422, detail="Delay must be at least one day")
    db_crop = _get_crop(session, id)
    if db_crop.crop_type_id is None:
        raise HTTPException(status_code=409, detail="Crop has no crop type")

    current = current_stage_entry(session, id)
    if current is None:
        raise HTTPException(status_code=409, detail="Crop has no current stage")
    stage = session.get(CropStage, current.stage_id)
    if stage is None:
        raise HTTPException(status_code=404, detail="Current crop stage not found")
    if next_stage_for(session, stage) is None:
        raise HTTPException(
            status_code=409, detail="Crop is in its final stage; nothing to delay"
        )

    try:
        entry = delay_current_stage(
            session, crop=db_crop, days=delay.days, at_ms=now_ms()
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    session.commit()
    session.refresh(entry)
    logger.info("Delayed crop %s stage %s by %d day(s)", id, stage.id, delay.days)
    dashboard_live.notify_topics_changed(all_schedules=True)
    return _history_public(session, entry)
