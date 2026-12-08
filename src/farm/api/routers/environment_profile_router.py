from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlmodel import Session

from database import get_session
from shared import (
    Environment,
    EnvironmentProfile,
    EnvironmentProfileCreate,
    EnvironmentProfilePatch,
    EnvironmentProfilePublic,
)

router = APIRouter(
    prefix="/environment-profile",
    tags=["environment-profile"]
)


def _get_profile(session: Session, profile_id: int) -> EnvironmentProfile:
    profile = session.get(EnvironmentProfile, profile_id)
    if profile is None or not profile.is_active:
        raise HTTPException(status_code=404, detail="Environment profile not found")
    return profile


def _assigned_environment_count(session: Session, profile_id: int) -> int:
    return len(
        session.exec(
            select(Environment)
            .where(Environment.environment_profile_id == profile_id)
            .where(Environment.is_active == True)  # noqa: E712
        ).all()
    )


def _validate_profile_fields(
    *,
    name: str | None,
    temperature_tolerance: float | None,
    target_humidity: float | None,
    humidity_tolerance: float | None,
) -> None:
    if name is not None and not name.strip():
        raise HTTPException(status_code=422, detail="Profile name cannot be blank")
    if temperature_tolerance is not None and temperature_tolerance < 0:
        raise HTTPException(status_code=422, detail="Temperature tolerance cannot be negative")
    if target_humidity is not None and not 0 <= target_humidity <= 100:
        raise HTTPException(status_code=422, detail="Target humidity must be between 0 and 100")
    if humidity_tolerance is not None and humidity_tolerance < 0:
        raise HTTPException(status_code=422, detail="Humidity tolerance cannot be negative")


@router.get("", response_model=List[EnvironmentProfilePublic], operation_id="listEnvironmentProfiles")
def get_environment_profiles(*, session: Session = Depends(get_session)):
    environment_profiles = session.exec(select(EnvironmentProfile)
                                        .where(EnvironmentProfile.is_active == True)).scalars().all()
    return environment_profiles


@router.get("/{id}", response_model=EnvironmentProfilePublic, operation_id="getEnvironmentProfile")
def get_environment_profile(*, session: Session = Depends(get_session), id: int, include_inactive: bool = False):
    query = select(EnvironmentProfile).where(EnvironmentProfile.id == id)
    if not include_inactive:
        query = query.where(EnvironmentProfile.is_active == True)
    environment_profile = session.exec(query).scalar_one_or_none()
    if environment_profile is None:
        raise HTTPException(status_code=404)
    return environment_profile


@router.post("", response_model=EnvironmentProfilePublic, operation_id="createEnvironmentProfile")
def post_environment_profile(*, session: Session = Depends(get_session), environment_profile: EnvironmentProfileCreate):
    _validate_profile_fields(
        name=environment_profile.name,
        temperature_tolerance=environment_profile.temperature_tolerance,
        target_humidity=environment_profile.target_humidity,
        humidity_tolerance=environment_profile.humidity_tolerance,
    )
    db_environment_profile = EnvironmentProfile.model_validate(environment_profile)
    db_environment_profile.name = environment_profile.name.strip()
    session.add(db_environment_profile)
    session.commit()
    session.refresh(db_environment_profile)
    return db_environment_profile


@router.patch("/{id}", response_model=EnvironmentProfilePublic, operation_id="updateEnvironmentProfile")
def patch_environment_profile(
    *,
    session: Session = Depends(get_session),
    id: int,
    environment_profile: EnvironmentProfilePatch,
):
    db_environment_profile = _get_profile(session, id)
    updates = environment_profile.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] is None:
        raise HTTPException(status_code=422, detail="Profile name cannot be null")

    _validate_profile_fields(
        name=updates.get("name"),
        temperature_tolerance=updates.get("temperature_tolerance"),
        target_humidity=updates.get("target_humidity"),
        humidity_tolerance=updates.get("humidity_tolerance"),
    )

    if updates.get("is_active") is False:
        assigned = _assigned_environment_count(session, id)
        if assigned:
            raise HTTPException(
                status_code=409,
                detail=f"Profile is assigned to {assigned} environment(s); reassign them first.",
            )

    for field, value in updates.items():
        if field == "name" and value is not None:
            value = value.strip()
        setattr(db_environment_profile, field, value)

    session.add(db_environment_profile)
    session.commit()
    session.refresh(db_environment_profile)
    return db_environment_profile


@router.delete("/{id}", response_model=EnvironmentProfilePublic, operation_id="deleteEnvironmentProfile")
def delete_environment_profile(*, session: Session = Depends(get_session), id: int):
    db_environment_profile = _get_profile(session, id)
    assigned = _assigned_environment_count(session, id)
    if assigned:
        raise HTTPException(
            status_code=409,
            detail=f"Profile is assigned to {assigned} environment(s); reassign them first.",
        )

    db_environment_profile.is_active = False
    session.add(db_environment_profile)
    session.commit()
    session.refresh(db_environment_profile)
    return db_environment_profile
