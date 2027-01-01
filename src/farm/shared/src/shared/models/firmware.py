from typing import Literal

from sqlmodel import Field, SQLModel

FirmwareNodeType = Literal["environment", "plant"]


class BoardPin(SQLModel):
    pin: str
    pwm: bool = True
    note: str | None = None


class BoardReservedPin(SQLModel):
    pin: str
    name: str
    reason: str


class BoardDefaultPins(SQLModel):
    light_relay_pin: str | None = None
    heat_relay_pin: str | None = None
    humidity_relay_pin: str | None = None
    valve_pin: str | None = None
    flow_meter_pin: str | None = None


class BoardInfo(SQLModel):
    board_id: str
    name: str
    pins: list[BoardPin]
    reserved: list[BoardReservedPin] = Field(default_factory=list)
    default_pins: BoardDefaultPins = Field(default_factory=BoardDefaultPins)
    default_relay_active_low: bool = False


class PwmOutputConfig(SQLModel):
    name: str
    pin: str


class NodeConfigInput(SQLModel):
    node_type: FirmwareNodeType
    board_id: str
    relay_active_low: bool
    light_relay_pin: str | None = None
    heat_relay_pin: str | None = None
    humidity_relay_pin: str | None = None
    valve_pin: str | None = None
    flow_meter_pin: str | None = None
    pwm_outputs: list[PwmOutputConfig] = Field(default_factory=list)
    release_filename: str


class FirmwareReleasePublic(SQLModel):
    filename: str
    name: str
    node_type: str
    protocol_version: int
    build_seq: int
    size_bytes: int
    uploaded_at: int


class FirmwareReleaseUpload(SQLModel):
    filename: str
    content_base64: str


class FirmwareFileContent(SQLModel):
    filename: str
    content_base64: str


class NodeInstallerRequest(SQLModel):
    release_filename: str | None = None


class NodeIdentifyResponse(SQLModel):
    ok: bool
    command: str
    node_id: int
    seq: int | None = None
