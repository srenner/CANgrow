"""Minimal client for the CAN service's local Unix-socket control channel."""

import json
import socket
from typing import Any

MAX_REQUEST_BYTES = 4096
CLIENT_TIMEOUT_SECONDS = 5.0


def send_can_control_request(
    socket_path: str,
    request: dict[str, Any],
    *,
    timeout: float = CLIENT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.settimeout(timeout)
    try:
        client.connect(socket_path)
        stream = client.makefile("rwb")
        try:
            stream.write((json.dumps(request) + "\n").encode("utf-8"))
            stream.flush()
            line = stream.readline(MAX_REQUEST_BYTES)
        finally:
            stream.close()
    finally:
        client.close()
    if not line:
        raise RuntimeError("control service closed the connection without a reply")
    response = json.loads(line.decode("utf-8"))
    if not isinstance(response, dict):
        raise RuntimeError("control service returned an invalid response")
    return response
