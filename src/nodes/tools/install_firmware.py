#!/usr/bin/env python3
"""Install a packaged CANgrow firmware release onto a mounted CIRCUITPY drive.

This file is copied into each release zip as ``install.py`` by
``build_release.py``. It runs on the host, not on the Feather: it finds the
CircuitPython drive, verifies the bundled files against ``manifest.json``, and
copies them into ``CIRCUITPY/`` without deleting unrelated files.
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import string
import sys
from pathlib import Path, PurePosixPath


class InstallError(RuntimeError):
    """The target drive or release files are not usable."""


def _out(message: str) -> None:
    sys.stdout.write(f"{message}\n")


def _err(message: str) -> None:
    sys.stderr.write(f"error: {message}\n")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _looks_like_circuitpy(root: Path) -> bool:
    try:
        boot_info = (root / "boot_out.txt").read_text(
            encoding="utf-8", errors="replace"
        )
    except OSError:
        return False
    return "CircuitPython" in boot_info


def _candidate_drives() -> list[Path]:
    candidates: list[Path] = []
    if os.name == "nt":
        for letter in string.ascii_uppercase[2:]:
            root = Path(f"{letter}:\\")
            if root.exists():
                candidates.append(root)
    elif sys.platform == "darwin":
        candidates.extend(Path("/Volumes").glob("*"))
    else:
        user = Path.home().name
        patterns = [
            f"/run/media/{user}/*",
            f"/media/{user}/*",
            "/run/media/*/*",
            "/media/*/*",
            "/mnt/*",
        ]
        for pattern in patterns:
            candidates.extend(Path(path) for path in glob.glob(pattern))
    return candidates


def _find_circuitpy_drives() -> list[Path]:
    found: dict[str, Path] = {}
    for candidate in _candidate_drives():
        if not candidate.is_dir():
            continue
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if _looks_like_circuitpy(resolved):
            found.setdefault(str(resolved), resolved)
    return sorted(found.values(), key=str)


def _select_target(target_arg: str | None, force: bool) -> Path:
    if target_arg is not None:
        target = Path(target_arg).expanduser().resolve()
    else:
        drives = _find_circuitpy_drives()
        if not drives:
            raise InstallError(
                "CIRCUITPY drive not found. Plug in the Feather, make sure "
                "CircuitPython is installed, or pass --target <mount path>."
            )
        if len(drives) > 1:
            listing = ", ".join(str(path) for path in drives)
            raise InstallError(
                f"multiple CircuitPython drives found ({listing}); "
                "pass --target <mount path>"
            )
        target = drives[0]

    if not target.is_dir():
        raise InstallError(f"target is not a directory: {target}")
    if not force and not _looks_like_circuitpy(target):
        raise InstallError(
            f"{target} does not look like a CircuitPython drive "
            "(boot_out.txt missing or not CircuitPython); use --force to override"
        )
    return target


def _safe_relative(name: str) -> Path:
    if not name or "\\" in name:
        raise InstallError(f"invalid path in manifest: {name!r}")
    relative = PurePosixPath(name)
    if relative.is_absolute() or any(
        part in ("", ".", "..") for part in relative.parts
    ):
        raise InstallError(f"invalid path in manifest: {name!r}")
    return Path(*relative.parts)


def _load_manifest(release_dir: Path) -> dict:
    manifest_path = release_dir / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InstallError(f"could not read {manifest_path}: {exc}") from exc
    if not isinstance(manifest, dict):
        raise InstallError(f"{manifest_path} is not a JSON object")
    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        raise InstallError(f"{manifest_path} has no file list")
    for name, digest in files.items():
        if not isinstance(name, str) or not isinstance(digest, str):
            raise InstallError(f"{manifest_path} has an invalid file entry")
    return manifest


def install(release_dir: Path, target: Path, *, dry_run: bool, reset_config: bool) -> None:
    manifest = _load_manifest(release_dir)
    firmware_dir = release_dir / "firmware"
    files: dict[str, str] = manifest["files"]

    planned: list[tuple[Path, bytes, str]] = []
    kept_config = False
    for name, digest in sorted(files.items()):
        relative = _safe_relative(name)
        source = firmware_dir / relative
        try:
            data = source.read_bytes()
        except OSError as exc:
            raise InstallError(f"missing release file {source}: {exc}") from exc
        if _sha256(data) != digest:
            raise InstallError(
                f"release file {source} does not match its manifest checksum; "
                "re-extract the archive"
            )
        if relative == Path("config.py") and not reset_config:
            if (target / relative).is_file():
                kept_config = True
                continue
        planned.append((relative, data, digest))

    if dry_run:
        for relative, _data, _digest in planned:
            _out(f"would copy {relative.as_posix()}")
        if kept_config:
            _out("would keep existing config.py")
        return

    for relative, data, digest in planned:
        destination = target / relative
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
            if _sha256(destination.read_bytes()) != digest:
                raise InstallError(f"verification failed after copying {destination}")
        except OSError as exc:
            raise InstallError(f"could not copy {destination}: {exc}") from exc

    if kept_config:
        _out("Kept existing config.py (pass --reset-config to replace it).")
    name = manifest.get("name", "firmware")
    version = manifest.get("firmware_version", "?")
    _out(f"Installed {name} v{version}: copied {len(planned)} files to {target}.")
    _out("Wait for the board to reload before unplugging it.")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Install packaged CANgrow firmware onto a mounted CIRCUITPY drive."
    )
    parser.add_argument(
        "--target",
        default=None,
        metavar="PATH",
        help="CIRCUITPY mount path (auto-detected when omitted)",
    )
    parser.add_argument(
        "--reset-config",
        action="store_true",
        help="overwrite an existing config.py with the release default",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="list files that would be copied without writing",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="skip the CircuitPython boot_out.txt check for --target",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    release_dir = Path(__file__).resolve().parent
    try:
        target = _select_target(args.target, args.force)
        install(
            release_dir,
            target,
            dry_run=args.dry_run,
            reset_config=args.reset_config,
        )
    except InstallError as exc:
        _err(str(exc))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
