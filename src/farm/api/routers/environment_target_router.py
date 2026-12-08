import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from database import get_session
from shared.models.environment_profile import EnvironmentProfile
from shared.models.environment_target import (
    ActiveTargets,
    EnvironmentSchedulePublic,
    EnvironmentScheduleUpdate,
    EnvironmentTarget,
    EnvironmentTargetPublic,
    ScheduleTargets,
)
from shared.schedule import active_targets, validate_bands

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/environment-schedule",
    tags=["environment-schedule"]
)


def _get_profile(session: Session, profile_id: int) -> EnvironmentProfile:
    profile = session.get(EnvironmentProfile, profile_id)
    if profile is None or not profile.is_active:
        raise HTTPException(status_code=404, detail="Environment profile not found")
    return profile


def _get_bands(session: Session, profile_id: int) -> List[EnvironmentTarget]:
    return list(
        session.exec(
            select(EnvironmentTarget)
            .where(EnvironmentTarget.environment_profile_id == profile_id)
            .where(EnvironmentTarget.is_active == True)  # noqa: E712
            .order_by(
                EnvironmentTarget.day,
                EnvironmentTarget.start_minute,
                EnvironmentTarget.kind,
            )
        ).all()
    )


def _to_schedule(
    profile: EnvironmentProfile, bands: List[EnvironmentTarget]
) -> EnvironmentSchedulePublic:
    return EnvironmentSchedulePublic(
        environment_profile_id=profile.id or 0,
        targets=ScheduleTargets(
            target_temperature=profile.target_temperature,
            temperature_tolerance=profile.temperature_tolerance,
            target_humidity=profile.target_humidity,
            humidity_tolerance=profile.humidity_tolerance,
        ),
        bands=[EnvironmentTargetPublic.model_validate(band) for band in bands],
        active=ActiveTargets(**active_targets(bands, profile)),
    )


@router.get(
    "/{environmentProfileId}",
    response_model=EnvironmentSchedulePublic,
    operation_id="getEnvironmentSchedule",
)
def get_environment_schedule(
    *, session: Session = Depends(get_session), environmentProfileId: int
):
    profile = _get_profile(session, environmentProfileId)
    return _to_schedule(profile, _get_bands(session, environmentProfileId))


@router.put(
    "/{environmentProfileId}",
    response_model=EnvironmentSchedulePublic,
    operation_id="updateEnvironmentSchedule",
)
def update_environment_schedule(
    *,
    session: Session = Depends(get_session),
    environmentProfileId: int,
    schedule: EnvironmentScheduleUpdate,
):
    profile = _get_profile(session, environmentProfileId)
    targets = schedule.targets

    errors: list[str] = []
    if targets.temperature_tolerance is not None and targets.temperature_tolerance < 0:
        errors.append("temperature tolerance cannot be negative")
    if targets.humidity_tolerance is not None and targets.humidity_tolerance < 0:
        errors.append("humidity tolerance cannot be negative")
    if targets.target_humidity is not None and not 0 <= targets.target_humidity <= 100:
        errors.append("target humidity must be between 0 and 100")

    candidate_bands = [
        EnvironmentTarget(
            environment_profile_id=environmentProfileId,
            **band.model_dump(),
        )
        for band in schedule.bands
    ]
    errors.extend(validate_bands(candidate_bands))

    if errors:
        raise HTTPException(status_code=422, detail="; ".join(errors))

    profile.target_temperature = targets.target_temperature
    profile.temperature_tolerance = targets.temperature_tolerance
    profile.target_humidity = targets.target_humidity
    profile.humidity_tolerance = targets.humidity_tolerance
    session.add(profile)

    for band in _get_bands(session, environmentProfileId):
        band.is_active = False
        session.add(band)

    for band in candidate_bands:
        session.add(band)

    session.commit()
    session.refresh(profile)

    logger.info(
        "Replaced schedule for profile %s with %d bands",
        environmentProfileId,
        len(candidate_bands),
    )

    return _to_schedule(profile, _get_bands(session, environmentProfileId))
