#!/usr/bin/env python3
"""Build a user-installable firmware release zip for a CircuitPython node.

The release contains a ``CIRCUITPY/``-ready firmware tree, pinned Adafruit
CircuitPython libraries, and a standalone host installer. Output goes to
``site/public/firmware`` by default and is not committed.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import shutil
import stat
import sys
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

REPO_ROOT = Path(__file__).resolve().parents[3]
TOOLS_DIR = Path(__file__).resolve().parent

BUNDLE_RELEASE = "20261225"
BUNDLE_URL = (
    "https://github.com/adafruit/Adafruit_CircuitPython_Bundle/releases/download/"
    f"{BUNDLE_RELEASE}/adafruit-circuitpython-bundle-py-{BUNDLE_RELEASE}.zip"
)
BUNDLE_FILENAME = f"adafruit-circuitpython-bundle-py-{BUNDLE_RELEASE}.zip"
ZIP_TIMESTAMP = (1980, 1, 1, 0, 0, 0)
RELEASE_NOTES_DIR = REPO_ROOT / "site" / "src" / "content" / "releases"

NODE_SPECS = {
    "environment": {
        "name": "cangrow-env",
        "node_type": "environment",
        "source_dir": "environment",
        "common_files": ("protocol.py", "identity.py", "can_link.py", "pwm_output.py", "health.py"),
        "libraries": ("adafruit_bme680.py", "adafruit_mcp2515", "adafruit_bus_device"),
        "required_libraries": (
            "adafruit_bme680.py",
            "adafruit_mcp2515/__init__.py",
            "adafruit_bus_device/__init__.py",
        ),
        "hardware_note": "BME688 sensor and CAN adapter for an environment node",
        "disabled_note": (
            "Light and heat relay pins are configured in config.py; humidity "
            "remains disabled until its pin is wired."
        ),
    },
    "plant": {
        "name": "cangrow-plant",
        "node_type": "plant",
        "source_dir": "plant",
        "common_files": ("protocol.py", "identity.py", "can_link.py", "pwm_output.py", "health.py"),
        "libraries": ("adafruit_seesaw", "adafruit_mcp2515", "adafruit_bus_device"),
        "required_libraries": (
            "adafruit_seesaw/__init__.py",
            "adafruit_seesaw/seesaw.py",
            "adafruit_mcp2515/__init__.py",
            "adafruit_bus_device/__init__.py",
        ),
        "hardware_note": "STEMMA soil sensor and CAN adapter for a plant node",
        "disabled_note": (
            "The water valve and flow meter are disabled by default until their "
            "pins and polarity are configured in config.py."
        ),
    },
}


class BuildError(RuntimeError):
    """A release input is missing or invalid."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _version_int(version_path: Path, name: str) -> int:
    tree = ast.parse(version_path.read_text(encoding="utf-8"), filename=str(version_path))
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if any(isinstance(target, ast.Name) and target.id == name for target in node.targets):
            value = ast.literal_eval(node.value)
            if isinstance(value, int) and not isinstance(value, bool):
                return value
            break
    raise BuildError(f"{name} is not an integer in {version_path}")


def _cache_path() -> Path:
    cache_home = os.environ.get("XDG_CACHE_HOME")
    root = Path(cache_home).expanduser() if cache_home else Path.home() / ".cache"
    return root / "cangrow-firmware" / BUNDLE_FILENAME


def _locate_bundle(bundle_zip: Path | None) -> Path:
    if bundle_zip is not None:
        path = bundle_zip.expanduser().resolve()
        if not path.is_file():
            raise BuildError(f"bundle zip not found: {path}")
        return path

    path = _cache_path()
    if path.is_file():
        return path

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".download")
    sys.stdout.write(f"Downloading Adafruit CircuitPython bundle {BUNDLE_RELEASE}...\n")
    try:
        with urllib.request.urlopen(BUNDLE_URL, timeout=60) as response:  # noqa: S310
            with temporary.open("wb") as output:
                shutil.copyfileobj(response, output)
        temporary.replace(path)
    except Exception as exc:
        temporary.unlink(missing_ok=True)
        raise BuildError(
            f"could not download library bundle {BUNDLE_URL}: {exc}; "
            "pass --bundle-zip with a local copy"
        ) from exc
    return path


def _library_files(bundle_path: Path, spec: dict) -> dict[str, bytes]:
    wanted = tuple(spec["libraries"])
    selected: dict[str, bytes] = {}
    try:
        with zipfile.ZipFile(bundle_path) as bundle:
            for info in bundle.infolist():
                if info.is_dir():
                    continue
                parts = PurePosixPath(info.filename).parts
                if "lib" not in parts:
                    continue
                lib_index = parts.index("lib")
                relative_parts = parts[lib_index + 1 :]
                if not relative_parts or ".." in relative_parts or "__pycache__" in relative_parts:
                    continue
                relative = PurePosixPath(*relative_parts).as_posix()
                if not any(
                    relative == entry or relative.startswith(f"{entry}/")
                    for entry in wanted
                ):
                    continue
                selected[relative] = bundle.read(info)
    except (OSError, zipfile.BadZipFile) as exc:
        raise BuildError(f"could not read bundle {bundle_path}: {exc}") from exc

    missing = [
        entry for entry in spec["required_libraries"] if entry not in selected
    ]
    if missing:
        raise BuildError(
            f"bundle {bundle_path} is missing libraries: {', '.join(missing)}"
        )
    return selected


def _firmware_files(spec: dict, libraries: dict[str, bytes]) -> dict[str, bytes]:
    nodes_root = REPO_ROOT / "src" / "nodes"
    node_root = nodes_root / spec["source_dir"]
    files: dict[str, bytes] = {}

    for name in spec["common_files"]:
        source = nodes_root / "common" / name
        if not source.is_file():
            raise BuildError(f"missing common firmware file: {source}")
        files[name] = source.read_bytes()

    node_sources = sorted(node_root.glob("*.py"))
    if not node_sources:
        raise BuildError(f"no firmware files found in {node_root}")
    for source in node_sources:
        files[source.name] = source.read_bytes()

    for relative, data in sorted(libraries.items()):
        files[f"lib/{relative}"] = data
    return files


def _readme(spec: dict, protocol_version: int, build_seq: int) -> str:
    return f"""CANgrow {spec["node_type"]} node firmware v{protocol_version}.{build_seq}

Requirements
- Adafruit Feather RP2040 CAN Bus with CircuitPython installed
- Hardware wired for this node ({spec["hardware_note"]})
- A USB cable that supports data, not only power

Install
1. Connect the Feather and wait for the CIRCUITPY drive to appear.
2. Extract this archive, then run:
   - Linux/macOS: python3 install.py
   - Windows: py install.py
3. Wait for the board to reload before unplugging it.

If more than one CircuitPython drive is mounted, pass its path:
  python3 install.py --target /path/to/CIRCUITPY

The installer always replaces config.py and version.py with the files in this
release. It never deletes other files on the drive.

Manual install: copy the contents of firmware/ into the root of CIRCUITPY/,
including lib/. Copy config.py and version.py too.

{spec["disabled_note"]}
"""


def _add_bytes(
    archive: zipfile.ZipFile,
    arcname: str,
    data: bytes,
    *,
    executable: bool = False,
) -> None:
    info = zipfile.ZipInfo(arcname, date_time=ZIP_TIMESTAMP)
    info.create_system = 3
    info.compress_type = zipfile.ZIP_DEFLATED
    mode = 0o755 if executable else 0o644
    info.external_attr = (stat.S_IFREG | mode) << 16
    archive.writestr(info, data)


def _warn_release_notes(spec: dict, protocol_version: int, build_seq: int) -> None:
    if not RELEASE_NOTES_DIR.is_dir():
        return
    matching = []
    for path in sorted(RELEASE_NOTES_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        if not text.startswith("---"):
            continue
        frontmatter = text.split("---", 2)[1]
        fields = {}
        for line in frontmatter.splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip().strip('"').strip("'")
        if fields.get("node_type") != spec["node_type"]:
            continue
        try:
            note_protocol = int(fields.get("protocol_version", ""))
            note_seq = int(fields.get("build_seq", ""))
        except ValueError:
            continue
        matching.append((path, note_protocol, note_seq))
    exact = [
        path
        for path, note_protocol, note_seq in matching
        if note_protocol == protocol_version and note_seq == build_seq
    ]
    if not exact:
        sys.stderr.write(
            f"warning: no release note for {spec['node_type']} "
            f"v{protocol_version}.{build_seq} in {RELEASE_NOTES_DIR}\n"
        )
    for path, note_protocol, note_seq in matching:
        if note_seq == build_seq and note_protocol != protocol_version:
            sys.stderr.write(
                f"warning: {path} has protocol {note_protocol}, "
                f"version.py has {protocol_version}\n"
            )


def build_release(
    *,
    node: str,
    output_dir: Path,
    bundle_zip: Path | None,
) -> Path:
    spec = NODE_SPECS[node]
    node_root = REPO_ROOT / "src" / "nodes" / spec["source_dir"]
    version_path = node_root / "version.py"
    protocol_version = _version_int(version_path, "PROTOCOL_VERSION")
    build_seq = _version_int(version_path, "BUILD_SEQ")
    if build_seq < 0 or build_seq > 0xFFFFFFFF:
        raise BuildError("build_seq must be between 0 and 4294967295")
    if protocol_version < 0 or protocol_version > 0xFF:
        raise BuildError("protocol version must be between 0 and 255")

    bundle_path = _locate_bundle(bundle_zip)
    libraries = _library_files(bundle_path, spec)
    firmware = _firmware_files(spec, libraries)

    release_name = f"{spec['name']}-v{protocol_version}.{build_seq}"
    manifest = {
        "name": spec["name"],
        "node_type": spec["node_type"],
        "protocol_version": protocol_version,
        "build_seq": build_seq,
        "circuitpython_library_bundle": BUNDLE_RELEASE,
        "files": {name: _sha256(data) for name, data in sorted(firmware.items())},
    }

    installer = (TOOLS_DIR / "install_firmware.py").read_bytes()
    third_party = (TOOLS_DIR / "THIRD_PARTY_LICENSES.txt").read_bytes()
    entries: dict[str, bytes] = {
        f"{release_name}/README.txt": _readme(
            spec, protocol_version, build_seq
        ).encode("utf-8"),
        f"{release_name}/install.py": installer,
        f"{release_name}/manifest.json": (
            json.dumps(manifest, indent=2, sort_keys=True) + "\n"
        ).encode("utf-8"),
        f"{release_name}/THIRD_PARTY_LICENSES.txt": third_party,
    }
    for name, data in firmware.items():
        entries[f"{release_name}/firmware/{name}"] = data

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{release_name}.zip"
    temporary = output_path.with_name(f"{output_path.name}.tmp")
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for arcname in sorted(entries):
                _add_bytes(
                    archive,
                    arcname,
                    entries[arcname],
                    executable=arcname.endswith("/install.py"),
                )
        temporary.replace(output_path)
    finally:
        temporary.unlink(missing_ok=True)

    _warn_release_notes(spec, protocol_version, build_seq)
    return output_path


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build a user-installable CircuitPython firmware release zip."
    )
    parser.add_argument(
        "--node",
        choices=sorted(NODE_SPECS),
        default="environment",
        help="node firmware to package (default: environment)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "site" / "public" / "firmware",
        help=(
            "directory for the release zip "
            "(default: <repo>/site/public/firmware)"
        ),
    )
    parser.add_argument(
        "--bundle-zip",
        type=Path,
        default=None,
        help=(
            "use this local Adafruit CircuitPython bundle zip instead of "
            f"downloading release {BUNDLE_RELEASE}"
        ),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        output = build_release(
            node=args.node,
            output_dir=args.output.expanduser().resolve(),
            bundle_zip=args.bundle_zip,
        )
    except (BuildError, OSError, ValueError, SyntaxError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 1
    sys.stdout.write(f"Built {output}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
