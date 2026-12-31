"""CLI client for the service's local CAN control socket."""

import argparse
import json
import sys

from cangrow_service.can import protocol
from cangrow_service.can.control import send_control_request
from cangrow_service.config import DEFAULT_CONTROL_SOCKET


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Send a command to a node through the CANgrow service."
    )
    parser.add_argument(
        "command",
        choices=(
            "identify",
            "all-off",
            "factory-reset",
            "set-heartbeat",
            "heat-on",
            "heat-off",
            "set-pwm",
        ),
        help="command to send to the node",
    )
    parser.add_argument(
        "node_id",
        type=int,
        help="assigned node Id",
    )
    parser.add_argument(
        "--arg",
        type=int,
        default=0,
        help="optional command argument byte (0-255, default 0)",
    )
    parser.add_argument(
        "--interval-ms",
        type=int,
        default=None,
        help="heartbeat interval in milliseconds (required for set-heartbeat)",
    )
    parser.add_argument(
        "--duty",
        type=int,
        default=None,
        help="PWM duty 0-100 (required for set-pwm; --arg is the output index)",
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
    if not 1 <= args.node_id <= 0xFFFF:
        parser.error("node_id must be between 1 and 65535")
    if not 0 <= args.arg <= 0xFF:
        parser.error("--arg must be between 0 and 255")
    if args.command == "set-pwm":
        if args.duty is None:
            parser.error("--duty is required for set-pwm")
        if not 0 <= args.duty <= 100:
            parser.error("--duty must be between 0 and 100")
        if args.interval_ms is not None:
            parser.error("--interval-ms is not valid with set-pwm")
    elif args.duty is not None:
        parser.error("--duty is only valid with set-pwm")
    if args.command == "set-heartbeat":
        if args.interval_ms is None:
            parser.error("--interval-ms is required for set-heartbeat")
        if not (
            protocol.MIN_HEARTBEAT_INTERVAL_MS
            <= args.interval_ms
            <= protocol.MAX_HEARTBEAT_INTERVAL_MS
        ):
            parser.error(
                "--interval-ms must be between "
                f"{protocol.MIN_HEARTBEAT_INTERVAL_MS} and "
                f"{protocol.MAX_HEARTBEAT_INTERVAL_MS}"
            )
        if args.arg != 0:
            parser.error("--arg is not used with set-heartbeat")
    elif args.interval_ms is not None:
        parser.error("--interval-ms is only valid with set-heartbeat")

    # This dict becomes one JSON line on the service's Unix control socket.
    # The CLI never touches CAN directly; the service owns the bus and sends
    # the command frame for this node Id.
    request = {
        "command": args.command,
        "node_id": args.node_id,
        "arg": args.arg,
    }
    if args.interval_ms is not None:
        request["interval_ms"] = args.interval_ms
    if args.duty is not None:
        request["duty"] = args.duty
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
    detail = f"seq {response.get('seq')}"
    if response.get("interval_ms") is not None:
        detail += f", interval {response['interval_ms']} ms"
    sys.stdout.write(
        f"{response.get('command')} sent to CAN node {response.get('node_id')} "
        f"({detail})\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
