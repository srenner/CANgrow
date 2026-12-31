"""Farm-managed board catalog, firmware releases, and installer generation."""

from __future__ import annotations

import ast
import base64
import binascii
import hashlib
import io
import json
import logging
import os
import re
import zipfile
from pathlib import Path, PurePosixPath

from shared.config import Settings
from shared.models.firmware import (
    BoardInfo,
    FirmwareFileContent,
    FirmwareReleasePublic,
    FirmwareReleaseUpload,
    NodeConfigInput,
)

logger = logging.getLogger(__name__)

API_DIR = Path(__file__).resolve().parent
BOARD_CATALOG_PATH = API_DIR / "board_catalog.json"
STARTER_DIR = API_DIR / "starter_firmware"
INSTALLER_SOURCE = (
    API_DIR.parents[1] / "nodes" / "tools" / "install_firmware.py"
)
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
_SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class FirmwareError(ValueError):
    """Invalid firmware release, board choice, or node configuration."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _decode_base64(value: str) -> bytes:
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise FirmwareError("content_base64 is not valid base64") from exc
    if len(raw) > MAX_UPLOAD_BYTES:
        raise FirmwareError("firmware file is too large")
    return raw


def encode_base64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def load_board_catalog() -> list[BoardInfo]:
    raw = json.loads(BOARD_CATALOG_PATH.read_text(encoding="utf-8"))
    return [BoardInfo.model_validate(entry) for entry in raw]


def board_catalog_map() -> dict[str, BoardInfo]:
    return {board.board_id: board for board in load_board_catalog()}


def _version_values(version_path: Path) -> tuple[int, int]:
    tree = ast.parse(version_path.read_text(encoding="utf-8"), filename=str(version_path))
    values: dict[str, int] = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id in (
                "PROTOCOL_VERSION",
                "BUILD_SEQ",
            ):
                value = ast.literal_eval(node.value)
                if isinstance(value, int) and not isinstance(value, bool):
                    values[target.id] = value
    try:
        return values["PROTOCOL_VERSION"], values["BUILD_SEQ"]
    except KeyError as exc:
        raise FirmwareError(f"missing version constants in {version_path}") from exc


def _add_zip_bytes(
    archive: zipfile.ZipFile,
    arcname: str,
    data: bytes,
    executable: bool = False,
) -> None:
    info = zipfile.ZipInfo(arcname, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.compress_type = zipfile.ZIP_DEFLATED
    mode = 0o755 if executable else 0o644
    info.external_attr = (0o100000 | mode) << 16
    archive.writestr(info, data)


def build_starter_zip() -> bytes:
    if not STARTER_DIR.is_dir():
        raise FirmwareError("starter firmware files are missing on the farm")
    if not INSTALLER_SOURCE.is_file():
        raise FirmwareError(f"installer source not found: {INSTALLER_SOURCE}")
    protocol_version, build_seq = _version_values(STARTER_DIR / "version.py")
    files: dict[str, bytes] = {}
    for path in sorted(STARTER_DIR.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(STARTER_DIR)
        if "__pycache__" in relative.parts or path.suffix == ".pyc":
            continue
        if len(relative.parts) == 1 and path.name in (
            "THIRD_PARTY_LICENSES.txt",
        ):
            continue
        files[relative.as_posix()] = path.read_bytes()
    if "config.py" not in files or "version.py" not in files:
        raise FirmwareError("starter firmware needs config.py and version.py")
    if "lib/adafruit_mcp2515/__init__.py" not in files:
        raise FirmwareError("starter firmware is missing its CAN libraries")
    installer = INSTALLER_SOURCE.read_bytes()
    license_path = STARTER_DIR / "THIRD_PARTY_LICENSES.txt"
    release_name = f"cangrow-starter-v{protocol_version}.{build_seq}"
    manifest = {
        "name": "cangrow-starter",
        "node_type": "starter",
        "protocol_version": protocol_version,
        "build_seq": build_seq,
        "files": {name: sha256(data) for name, data in sorted(files.items())},
    }
    readme = (
        f"CANgrow generic starter firmware v{protocol_version}.{build_seq}\n\n"
        "Starter firmware drives no outputs. It reports the board id and token\n"
        "to the farm so the node configuration wizard can build an installer.\n\n"
        "Install\n"
        "1. Connect the Feather and wait for the CIRCUITPY drive to appear.\n"
        "2. Extract this archive, then run:\n"
        "   - Linux/macOS: python3 install.py\n"
        "   - Windows: py install.py\n"
        "3. Wait for the board to reload before unplugging it.\n"
    )
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        _add_zip_bytes(
            archive, f"{release_name}/README.txt", readme.encode("utf-8")
        )
        _add_zip_bytes(
            archive,
            f"{release_name}/install.py",
            installer,
            executable=True,
        )
        if license_path.is_file():
            _add_zip_bytes(
                archive,
                f"{release_name}/THIRD_PARTY_LICENSES.txt",
                license_path.read_bytes(),
            )
        _add_zip_bytes(
            archive,
            f"{release_name}/manifest.json",
            (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"),
        )
        for name, data in sorted(files.items()):
            _add_zip_bytes(archive, f"{release_name}/firmware/{name}", data)
    return output.getvalue()


def _safe_relative(name: str) -> PurePosixPath:
    if not name or "\\" in name:
        raise FirmwareError(f"invalid path in manifest: {name!r}")
    relative = PurePosixPath(name)
    if relative.is_absolute() or any(
        part in ("", ".", "..") for part in relative.parts
    ):
        raise FirmwareError(f"invalid path in manifest: {name!r}")
    return relative


def _inspect_release(data: bytes) -> tuple[dict, str]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            manifest_name = next(
                (
                    name
                    for name in names
                    if name == "manifest.json" or name.endswith("/manifest.json")
                ),
                None,
            )
            if manifest_name is None:
                raise FirmwareError("release zip has no manifest.json")
            prefix = manifest_name[: -len("manifest.json")]
            try:
                manifest = json.loads(archive.read(manifest_name).decode("utf-8"))
            except (UnicodeDecodeError, ValueError) as exc:
                raise FirmwareError("release manifest is not valid JSON") from exc
            if not isinstance(manifest, dict):
                raise FirmwareError("release manifest must be a JSON object")
            name = manifest.get("name")
            node_type = manifest.get("node_type")
            protocol_version = manifest.get("protocol_version")
            build_seq = manifest.get("build_seq")
            files = manifest.get("files")
            if not isinstance(name, str) or not _SAFE_NAME.match(name):
                raise FirmwareError("release manifest has an invalid name")
            if node_type not in ("environment", "plant"):
                raise FirmwareError("release manifest has an invalid node_type")
            if (
                isinstance(protocol_version, bool)
                or not isinstance(protocol_version, int)
                or not 0 <= protocol_version <= 0xFF
            ):
                raise FirmwareError("release manifest has an invalid protocol_version")
            if (
                isinstance(build_seq, bool)
                or not isinstance(build_seq, int)
                or not 0 <= build_seq <= 0xFFFFFFFF
            ):
                raise FirmwareError("release manifest has an invalid build_seq")
            if not isinstance(files, dict) or not files:
                raise FirmwareError("release manifest has no file list")
            for file_name, digest in files.items():
                if not isinstance(file_name, str) or not isinstance(digest, str):
                    raise FirmwareError("release manifest has an invalid file entry")
                relative = _safe_relative(file_name)
                entry = f"{prefix}firmware/{relative.as_posix()}"
                if entry not in names:
                    raise FirmwareError(f"release zip is missing firmware/{file_name}")
                if sha256(archive.read(entry)) != digest:
                    raise FirmwareError(
                        f"release checksum mismatch for firmware/{file_name}"
                    )
            if "config.py" not in files or "version.py" not in files:
                raise FirmwareError("release must include config.py and version.py")
            if f"{prefix}install.py" not in names:
                raise FirmwareError("release zip has no install.py")
            return manifest, prefix
    except zipfile.BadZipFile as exc:
        raise FirmwareError("uploaded file is not a valid zip archive") from exc


def _release_filename(manifest: dict) -> str:
    return (
        f"{manifest['name']}-v{manifest['protocol_version']}."
        f"{manifest['build_seq']}.zip"
    )


def _release_public(
    filename: str, manifest: dict, size_bytes: int, uploaded_at_ms: int
) -> FirmwareReleasePublic:
    return FirmwareReleasePublic(
        filename=filename,
        name=manifest["name"],
        node_type=manifest["node_type"],
        protocol_version=manifest["protocol_version"],
        build_seq=manifest["build_seq"],
        size_bytes=size_bytes,
        uploaded_at=uploaded_at_ms,
    )


def list_releases(settings: Settings, node_type: str | None = None) -> list[FirmwareReleasePublic]:
    directory = Path(settings.FIRMWARE_RELEASES_DIR)
    if not directory.is_dir():
        return []
    releases: list[FirmwareReleasePublic] = []
    for path in directory.glob("*.zip"):
        try:
            data = path.read_bytes()
            manifest, _prefix = _inspect_release(data)
        except (OSError, FirmwareError) as exc:
            logger.warning("Skipping invalid firmware release %s: %s", path, exc)
            continue
        if node_type is not None and manifest["node_type"] != node_type:
            continue
        stat = path.stat()
        releases.append(
            _release_public(
                path.name,
                manifest,
                stat.st_size,
                int(stat.st_mtime * 1000),
            )
        )
    releases.sort(key=lambda item: (item.uploaded_at, item.build_seq), reverse=True)
    return releases


def upload_release(
    settings: Settings, upload: FirmwareReleaseUpload
) -> FirmwareReleasePublic:
    data = _decode_base64(upload.content_base64)
    manifest, _prefix = _inspect_release(data)
    filename = _release_filename(manifest)
    directory = Path(settings.FIRMWARE_RELEASES_DIR)
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / filename
    temporary = directory / f".{filename}.{os.getpid()}.tmp"
    try:
        temporary.write_bytes(data)
        temporary.replace(destination)
        stat = destination.stat()
    finally:
        temporary.unlink(missing_ok=True)
    logger.info(
        "Stored firmware release %s (%d bytes)", filename, stat.st_size
    )
    return _release_public(
        filename,
        manifest,
        stat.st_size,
        int(stat.st_mtime * 1000),
    )


def _release_path(settings: Settings, filename: str) -> Path:
    if (
        not filename
        or Path(filename).name != filename
        or filename in (".", "..")
        or not _SAFE_NAME.match(filename)
    ):
        raise FirmwareError("invalid release filename")
    path = Path(settings.FIRMWARE_RELEASES_DIR) / filename
    if not path.is_file():
        raise FirmwareError("firmware release not found")
    return path


def download_release(settings: Settings, filename: str) -> FirmwareFileContent:
    path = _release_path(settings, filename)
    data = path.read_bytes()
    _inspect_release(data)
    return FirmwareFileContent(
        filename=path.name, content_base64=encode_base64(data)
    )


def _optional_pin(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def normalize_node_config(
    config: NodeConfigInput,
) -> dict:
    boards = board_catalog_map()
    board = boards.get(config.board_id)
    if board is None:
        raise FirmwareError(
            f"Unsupported board {config.board_id!r}; it is not in the farm board catalog"
        )
    available = {pin.pin: pin for pin in board.pins}
    reserved = {pin.pin for pin in board.reserved}
    used: set[str] = set()

    def check_pin(pin: str | None, label: str, *, need_pwm: bool = False) -> str | None:
        pin = _optional_pin(pin)
        if pin is None:
            return None
        if pin in reserved:
            raise FirmwareError(f"{label} cannot use reserved pin {pin}")
        info = available.get(pin)
        if info is None:
            raise FirmwareError(f"{label} pin {pin!r} is not available on {board.name}")
        if need_pwm and not info.pwm:
            raise FirmwareError(f"Pin {pin} is not PWM capable on {board.name}")
        if pin in used:
            raise FirmwareError(f"Pin {pin} is assigned more than once")
        used.add(pin)
        return pin

    normalized = {
        "node_type": config.node_type,
        "board_id": board.board_id,
        "relay_active_low": bool(config.relay_active_low),
        "release_filename": config.release_filename,
        "light_relay_pin": None,
        "heat_relay_pin": None,
        "humidity_relay_pin": None,
        "valve_pin": None,
        "flow_meter_pin": None,
        "pwm_outputs": [],
    }
    if config.node_type == "environment":
        normalized["light_relay_pin"] = check_pin(
            config.light_relay_pin, "Light relay"
        )
        normalized["heat_relay_pin"] = check_pin(
            config.heat_relay_pin, "Heat relay"
        )
        normalized["humidity_relay_pin"] = check_pin(
            config.humidity_relay_pin, "Humidity relay"
        )
    else:
        normalized["valve_pin"] = check_pin(config.valve_pin, "Water valve")
        normalized["flow_meter_pin"] = check_pin(
            config.flow_meter_pin, "Flow meter"
        )

    names: set[str] = set()
    pwm_outputs: list[dict[str, str]] = []
    for output in config.pwm_outputs:
        name = output.name.strip()
        if not name:
            raise FirmwareError("PWM output name cannot be blank")
        if name.lower() in names:
            raise FirmwareError(f"PWM output name {name!r} is used more than once")
        names.add(name.lower())
        pin = check_pin(output.pin, f"PWM output {name}", need_pwm=True)
        if pin is None:
            raise FirmwareError(f"PWM output {name} needs a pin")
        pwm_outputs.append({"name": name, "pin": pin})
    normalized["pwm_outputs"] = pwm_outputs
    return normalized


def _config_defaults(config_bytes: bytes, source_name: str) -> list[tuple[str, object]]:
    tree = ast.parse(config_bytes.decode("utf-8"), filename=source_name)
    defaults: list[tuple[str, object]] = []
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name):
            continue
        try:
            value = ast.literal_eval(node.value)
        except (ValueError, SyntaxError) as exc:
            raise FirmwareError(
                f"release config.py has a non-literal setting {target.id}"
            ) from exc
        defaults.append((target.id, value))
    return defaults


def _generated_config(
    node_type: str,
    defaults: bytes,
    config: dict,
) -> bytes:
    overrides: dict[str, object]
    if node_type == "environment":
        overrides = {
            "NODE_TYPE": "env",
            "NODE_TYPE_CODE": 0x01,
            "RELAY_ACTIVE_LOW": config["relay_active_low"],
            "LIGHT_RELAY_PIN": config["light_relay_pin"],
            "HEAT_RELAY_PIN": config["heat_relay_pin"],
            "HUMIDITY_RELAY_PIN": config["humidity_relay_pin"],
            "PWM_OUTPUTS": config["pwm_outputs"],
        }
    else:
        valve_pin = config["valve_pin"]
        overrides = {
            "NODE_TYPE": "plant",
            "NODE_TYPE_CODE": 0x02,
            "VALVE_ACTIVE_LOW": (
                config["relay_active_low"] if valve_pin is not None else None
            ),
            "VALVE_RELAY_PIN": valve_pin,
            "FLOW_METER_PIN": config["flow_meter_pin"],
            "PWM_OUTPUTS": config["pwm_outputs"],
        }
    items = _config_defaults(defaults, "config.py")
    names = {name for name, _value in items}
    lines = [
        "# Generated by the CANgrow farm node configuration wizard.",
        "# Installer upgrades replace this file; use the wizard to change pins.",
        "",
    ]
    for name, value in items:
        if name in overrides:
            value = overrides[name]
        lines.append(f"{name} = {value!r}")
    for name, value in overrides.items():
        if name not in names:
            lines.append(f"{name} = {value!r}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def build_firmware_installer(
    settings: Settings,
    config: NodeConfigInput,
) -> FirmwareFileContent:
    normalized = normalize_node_config(config)
    node_type = normalized["node_type"]
    releases = list_releases(settings, node_type)
    if not any(
        release.filename == normalized["release_filename"] for release in releases
    ):
        raise FirmwareError(
            f"Firmware release {normalized['release_filename']!r} is not "
            f"available for {node_type} nodes"
        )
    return build_node_installer(settings, normalized)


def build_node_installer(
    settings: Settings,
    config: dict,
) -> FirmwareFileContent:
    node_type = config["node_type"]
    selected = config.get("release_filename")
    if not selected:
        releases = list_releases(settings, node_type)
        if not releases:
            raise FirmwareError(
                f"No firmware release uploaded for {node_type} nodes"
            )
        selected = releases[0].filename
    path = _release_path(settings, selected)
    data = path.read_bytes()
    manifest, prefix = _inspect_release(data)
    if manifest["node_type"] != node_type:
        raise FirmwareError(
            f"Release {path.name} is for {manifest['node_type']} nodes, not {node_type}"
        )

    config_entry = f"{prefix}firmware/config.py"
    version_entry = f"{prefix}firmware/version.py"
    manifest_entry = f"{prefix}manifest.json"
    with zipfile.ZipFile(io.BytesIO(data)) as source:
        names = set(source.namelist())
        if config_entry not in names or version_entry not in names:
            raise FirmwareError("release is missing config.py or version.py")
        generated = _generated_config(
            node_type, source.read(config_entry), config
        )
        updated_manifest = dict(manifest)
        files = dict(manifest["files"])
        files["config.py"] = sha256(generated)
        updated_manifest["files"] = files
        output = io.BytesIO()
        with zipfile.ZipFile(
            output, "w", compression=zipfile.ZIP_DEFLATED
        ) as target:
            for info in source.infolist():
                if info.filename == config_entry:
                    payload = generated
                elif info.filename == manifest_entry:
                    payload = (
                        json.dumps(updated_manifest, indent=2, sort_keys=True)
                        + "\n"
                    ).encode("utf-8")
                else:
                    payload = source.read(info)
                target.writestr(info, payload)
    version = (
        f"{manifest['protocol_version']}.{manifest['build_seq']}"
    )
    filename = f"{manifest['name']}-v{version}-setup.zip"
    return FirmwareFileContent(
        filename=filename, content_base64=encode_base64(output.getvalue())
    )
