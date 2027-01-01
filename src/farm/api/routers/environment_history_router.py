from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select
from database import get_session
from shared.models.environment import Environment
from shared.models.environment_history import (
    EnvironmentHistory,
    EnvironmentHistoryCreate,
    EnvironmentHistoryDay,
    EnvironmentHistoryEvent,
    EnvironmentHistoryPublic,
    EnvironmentHistorySummary,
)

GAP_THRESHOLD_MS = 5 * 60 * 1000
MAX_EVENTS = 50


@dataclass
class _DayBucket:
    samples: int = 0
    light_on: int = 0
    heat_on: int = 0
    temperatures: list[float] = field(default_factory=list)
    humidities: list[float] = field(default_factory=list)
    gases: list[float] = field(default_factory=list)

router = APIRouter(
    prefix="/environment-history",
    tags=["environment-history"]
)

@router.get("/latest/{environmentId}", response_model=EnvironmentHistoryPublic, operation_id="getLatestEnvironmentHistory")
def get_latest_environment_history(*, environmentId: int, session: Session = Depends(get_session)):
    environment_history = session.exec(select(EnvironmentHistory)
                                       .where(EnvironmentHistory.environment_id == environmentId)
                                       .order_by(EnvironmentHistory.datetime.desc())
                                       .limit(1)).one_or_none()

    if not environment_history:
        raise HTTPException(status_code=404, detail="Environment history not found")
    return environment_history

@router.get(
    "/{environmentId}",
    response_model=List[EnvironmentHistoryPublic],
    operation_id="listEnvironmentHistory",
)
def list_environment_history(
    *,
    session: Session = Depends(get_session),
    environmentId: int,
    limit: int = Query(default=500, ge=1, le=5000),
):
    environment = session.get(Environment, environmentId)
    if environment is None or not environment.is_active:
        raise HTTPException(status_code=404, detail="Environment not found")
    rows = session.exec(
        select(EnvironmentHistory)
        .where(EnvironmentHistory.environment_id == environmentId)
        .order_by(EnvironmentHistory.datetime.desc())
        .limit(limit)
    ).all()
    return list(reversed(rows))

@router.get(
    "/{environmentId}/summary",
    response_model=EnvironmentHistorySummary,
    operation_id="getEnvironmentHistorySummary",
)
def get_environment_history_summary(
    *,
    session: Session = Depends(get_session),
    environmentId: int,
    days: int = Query(default=7, ge=1, le=31),
):
    environment = session.get(Environment, environmentId)
    if environment is None or not environment.is_active:
        raise HTTPException(status_code=404, detail="Environment not found")

    today = datetime.now().astimezone().date()
    first_day = today - timedelta(days=days - 1)
    day_list = [first_day + timedelta(days=offset) for offset in range(days)]
    window_start = int(
        datetime.combine(first_day, time.min).astimezone().timestamp() * 1000
    )

    rows = session.exec(
        select(EnvironmentHistory)
        .where(
            EnvironmentHistory.environment_id == environmentId,
            EnvironmentHistory.datetime >= window_start,
        )
        .order_by(EnvironmentHistory.datetime.asc())
    ).all()

    buckets: dict[date, _DayBucket] = {day: _DayBucket() for day in day_list}
    events: list[EnvironmentHistoryEvent] = []
    previous: EnvironmentHistory | None = None

    for row in rows:
        bucket = buckets.get(datetime.fromtimestamp(row.datetime / 1000).date())
        if bucket is not None:
            bucket.samples += 1
            if row.light_status:
                bucket.light_on += 1
            if row.heat_status:
                bucket.heat_on += 1
            if row.temperature is not None:
                bucket.temperatures.append(row.temperature)
            if row.humidity is not None:
                bucket.humidities.append(row.humidity)
            if row.gas is not None:
                bucket.gases.append(row.gas)

        if previous is not None:
            gap_ms = row.datetime - previous.datetime
            if gap_ms > GAP_THRESHOLD_MS:
                missing_minutes = max(1, round(gap_ms / 60_000) - 1)
                events.append(
                    EnvironmentHistoryEvent(
                        datetime=previous.datetime,
                        kind="data_gap",
                        value=missing_minutes,
                    )
                )
            if (
                previous.light_status is not None
                and row.light_status is not None
                and previous.light_status != row.light_status
            ):
                events.append(
                    EnvironmentHistoryEvent(
                        datetime=row.datetime,
                        kind="light_on" if row.light_status else "light_off",
                        value=None,
                    )
                )
            if (
                previous.heat_status is not None
                and row.heat_status is not None
                and previous.heat_status != row.heat_status
            ):
                events.append(
                    EnvironmentHistoryEvent(
                        datetime=row.datetime,
                        kind="heat_on" if row.heat_status else "heat_off",
                        value=None,
                    )
                )
        previous = row

    def average(values: list[float]) -> float | None:
        return sum(values) / len(values) if values else None

    summary_days: list[EnvironmentHistoryDay] = []
    for day in day_list:
        bucket = buckets[day]
        summary_days.append(
            EnvironmentHistoryDay(
                day_start=int(
                    datetime.combine(day, time.min).astimezone().timestamp() * 1000
                ),
                sample_minutes=bucket.samples,
                temperature_min=min(bucket.temperatures) if bucket.temperatures else None,
                temperature_avg=average(bucket.temperatures),
                temperature_max=max(bucket.temperatures) if bucket.temperatures else None,
                humidity_min=min(bucket.humidities) if bucket.humidities else None,
                humidity_avg=average(bucket.humidities),
                humidity_max=max(bucket.humidities) if bucket.humidities else None,
                gas_avg=average(bucket.gases),
                gas_max=max(bucket.gases) if bucket.gases else None,
                light_on_minutes=bucket.light_on,
                heat_on_minutes=bucket.heat_on,
            )
        )

    events.sort(key=lambda event: event.datetime, reverse=True)
    return EnvironmentHistorySummary(days=summary_days, events=events[:MAX_EVENTS])


@router.post("", response_model=EnvironmentHistoryPublic, operation_id="createEnvironmentHistory")
def post_environment_history(*, session: Session = Depends(get_session), environment_history: EnvironmentHistoryCreate):
    db_environment_history = EnvironmentHistory.model_validate(environment_history)
    session.add(db_environment_history)
    session.commit()
    session.refresh(db_environment_history)
    return db_environment_history