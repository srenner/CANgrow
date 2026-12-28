"""CLI client for the service's local CAN control socket."""

import argparse
import json
import sys

from cangrow_service.can.control import send_control_request
from cangrow_service.config import DEFAULT_CONTROL_SOCKET


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Send a command to a node through the CANgrow service."
    )
    parser.add_argument(
        "command",
        choices=("identify", "all-off", "factory-reset"),
        help="command to send to the node",
    )
    parser.add_argument(
        "can_node_id",
        type=int,
        help="assigned CAN node ID",
    )
    parser.add_argument(
        "--arg",
        type=int,
        default=0,
        help="optional command argument byte (0-255, default 0)",
    )
    parser.add_argument(
        "--socket",
        default=DEFAULT_CONTROL_SOCKET,
        help=f"service control socket (default: {DEFAULT_CONTROL_SOCKET})",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if not 1 <= args.can_node_id <= 0xFFFF:
        parser.error("can_node_id must be between 1 and 65535")
    if not 0 <= args.arg <= 0xFF:
        parser.error("--arg must be between 0 and 255")

    # This dict becomes one JSON line on the service's Unix control socket.
    # The CLI never touches CAN directly; the service owns the bus and sends
    # the command frame for this CAN node ID.
    request = {
        "command": args.command,
        "can_node_id": args.can_node_id,
        "arg": args.arg,
    }
    try:
        response = send_control_request(args.socket, request)
    except (OSError, ValueError, RuntimeError) as exc:
        sys.stderr.write(
            f"error: could not reach CAN service at {args.socket}: {exc}\n"
        )
        return 1
    if not response.get("ok"):
        sys.stderr.write(f"error: {response.get('error', 'command failed')}\n")
        return 1
    # Success means the service accepted the request and put the CAN frame on
    # the bus; the node protocol has no command acknowledgement.
    sys.stdout.write(
        f"{response.get('command')} sent to CAN node {response.get('can_node_id')} "
        f"(seq {response.get('seq')})\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
