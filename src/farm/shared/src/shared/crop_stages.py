"""Crop stage advancement, history, and schedule resolution.

The API and the service share these helpers so both sides write the same
CropStageHistory rows with the same timestamp rules. Callers own transactions.
"""

from __future__ import annotations

import time
from typing import Iterable

from sqlmodel import Session, select

from shared.models.crop import Crop
from shared.models.crop_stage import CropStage, CropStageBand, CropStageHistory
from shared.schedule import active_targets

DAY_MS = 24 * 60 * 60 * 1000

REASON_INITIAL = "initial"
REASON_AUTO = "auto"
REASON_MANUAL = "manual"
REASON_PULLED_AHEAD = "pulled_ahead"
MOVE_REASONS = (REASON_MANUAL, REASON_PULLED_AHEAD)


def now_ms() -> int:
    return int(time.time() * 1000)


def ordered_stages(session: Session, crop_type_id: int) -> list[CropStage]:
    return list(
        session.exec(
            select(CropStage)
            .where(CropStage.crop_type_id == crop_type_id)
            .where(CropStage.is_active == True)  # noqa: E712
            .order_by(CropStage.sort_order, CropStage.id)
        ).all()
    )


def current_stage_entry(
    session: Session, crop_id: int
) -> CropStageHistory | None:
    return session.exec(
        select(CropStageHistory)
        .where(CropStageHistory.crop_id == crop_id)
        .where(CropStageHistory.left_at.is_(None))
        .order_by(CropStageHistory.entered_at.desc(), CropStageHistory.id.desc())
    ).first()


def stage_deadline(
    entry: CropStageHistory, stage: CropStage
) -> int | None:
    """When the open stay is next due to advance, if it can."""

    if entry.planned_end_at is not None:
        return entry.planned_end_at
    if stage.duration_days is None:
        return None
    return entry.entered_at + stage.duration_days * DAY_MS


def _next_stage(stages: list[CropStage], current: CropStage) -> CropStage | None:
    for index, stage in enumerate(stages):
        if stage.id == current.id:
            return stages[index + 1] if index + 1 < len(stages) else None
    return None


def next_stage_for(session: Session, stage: CropStage) -> CropStage | None:
    stages = ordered_stages(session, stage.crop_type_id)
    return _next_stage(stages, stage)


def open_stage(
    session: Session,
    *,
    crop_id: int,
    stage: CropStage,
    entered_at: int,
    reason: str,
) -> CropStageHistory:
    entry = CropStageHistory(
        crop_id=crop_id,
        stage_id=stage.id or 0,
        entered_at=entered_at,
        reason=reason,
    )
    session.add(entry)
    session.flush()
    return entry


def move_crop_to_stage(
    session: Session,
    *,
    crop: Crop,
    stage: CropStage,
    at_ms: int,
    reason: str,
) -> CropStageHistory:
    """Close the open stay at *at_ms* and open *stage* at the same moment."""

    current = current_stage_entry(session, crop.id or 0)
    if current is not None:
        if current.stage_id == stage.id:
            return current
        current.left_at = at_ms
        session.add(current)
    return open_stage(
        session,
        crop_id=crop.id or 0,
        stage=stage,
        entered_at=at_ms,
        reason=reason,
    )


def delay_current_stage(
    session: Session,
    *,
    crop: Crop,
    days: int,
    at_ms: int,
) -> CropStageHistory:
    entry = current_stage_entry(session, crop.id or 0)
    if entry is None:
        raise ValueError("Crop has no current stage")
    stage = session.get(CropStage, entry.stage_id)
    if stage is None:
        raise ValueError("Current stage not found")

    deadline = stage_deadline(entry, stage)
    base = deadline if deadline is not None else at_ms
    entry.planned_end_at = base + days * DAY_MS
    session.add(entry)
    return entry


def advance_due_stages(session: Session, at_ms: int) -> int:
    """Advance every open stay whose deadline has passed.

    Transitions are stamped at the missed deadline, so a service that was
    offline catches up with the times the stages actually changed. The caller
    commits.
    """

    transitions = 0
    open_entries = list(
        session.exec(
            select(CropStageHistory).where(CropStageHistory.left_at.is_(None))
        ).all()
    )

    for entry in open_entries:
        crop = session.get(Crop, entry.crop_id)
        if crop is None or not crop.is_active or crop.crop_type_id is None:
            continue
        stage = session.get(CropStage, entry.stage_id)
        if stage is None:
            continue
        stages = ordered_stages(session, crop.crop_type_id)

        while True:
            deadline = stage_deadline(entry, stage)
            following = _next_stage(stages, stage)
            if deadline is None or following is None or deadline > at_ms:
                break
            entry.left_at = deadline
            session.add(entry)
            entry = open_stage(
                session,
                crop_id=crop.id or 0,
                stage=following,
                entered_at=deadline,
                reason=REASON_AUTO,
            )
            stage = following
            transitions += 1

    return transitions


def stage_bands(session: Session, stage_id: int) -> list[CropStageBand]:
    return list(
        session.exec(
            select(CropStageBand)
            .where(CropStageBand.crop_stage_id == stage_id)
            .where(CropStageBand.is_active == True)  # noqa: E712
            .order_by(
                CropStageBand.day,
                CropStageBand.start_minute,
                CropStageBand.kind,
            )
        ).all()
    )


def stage_active_targets(
    stage: CropStage, bands: Iterable[CropStageBand]
) -> dict[str, object]:
    return active_targets(list(bands), stage)
