import logging
from typing import List

from fastapi import APIRouter, HTTPException, Query

import firmware
from shared.config import Settings
from shared.models.firmware import (
    BoardInfo,
    FirmwareFileContent,
    FirmwareReleasePublic,
    FirmwareReleaseUpload,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/firmware", tags=["firmware"])


@router.get("/boards", response_model=List[BoardInfo], operation_id="listFirmwareBoards")
def list_firmware_boards():
    try:
        return firmware.load_board_catalog()
    except (OSError, ValueError) as exc:
        logger.exception("Failed to load board catalog")
        raise HTTPException(status_code=500, detail=f"Board catalog unavailable: {exc}")


@router.get(
    "/releases",
    response_model=List[FirmwareReleasePublic],
    operation_id="listFirmwareReleases",
)
def list_firmware_releases(nodeType: str | None = None):
    if nodeType is not None and nodeType not in ("environment", "plant"):
        raise HTTPException(status_code=422, detail="nodeType must be environment or plant")
    return firmware.list_releases(Settings(), nodeType)


@router.post(
    "/releases",
    response_model=FirmwareReleasePublic,
    operation_id="uploadFirmwareRelease",
)
def upload_firmware_release(*, upload: FirmwareReleaseUpload):
    try:
        return firmware.upload_release(Settings(), upload)
    except firmware.FirmwareError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get(
    "/releases/{filename}/download",
    response_model=FirmwareFileContent,
    operation_id="downloadFirmwareRelease",
)
def download_firmware_release(*, filename: str):
    try:
        return firmware.download_release(Settings(), filename)
    except firmware.FirmwareError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get(
    "/starter",
    response_model=FirmwareFileContent,
    operation_id="downloadStarterFirmware",
)
def download_starter_firmware():
    try:
        data = firmware.build_starter_zip()
    except firmware.FirmwareError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    return FirmwareFileContent(
        filename="cangrow-starter.zip",
        content_base64=firmware.encode_base64(data),
    )
