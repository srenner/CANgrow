"""Local Unix-socket command channel for the CAN service."""

import json
import logging
import os
import socket
import stat
import threading
from typing import Any, Callable

logger = logging.getLogger(__name__)

MAX_REQUEST_BYTES = 4096
CLIENT_TIMEOUT_SECONDS = 5.0


class ControlServer:
    """Serves newline-delimited JSON command requests on a Unix socket."""

    def __init__(
        self,
        socket_path: str,
        handler: Callable[[dict[str, Any]], dict[str, Any]],
        stop_event: threading.Event,
    ) -> None:
        self.socket_path = socket_path
        self._handler = handler
        self._stop_event = stop_event
        self._socket: socket.socket | None = None
        self._thread = threading.Thread(
            target=self._run,
            name="can-control",
            daemon=True,
        )

    @property
    def thread(self) -> threading.Thread:
        return self._thread

    def start(self) -> None:
        self._remove_stale_socket()
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            server.bind(self.socket_path)
            os.chmod(self.socket_path, 0o600)
            server.listen(4)
            server.settimeout(0.2)
        except Exception:
            server.close()
            self._unlink_socket()
            raise
        self._socket = server
        self._thread.start()
        logger.info("CAN control socket listening at %s", self.socket_path)

    def close(self) -> None:
        server = self._socket
        self._socket = None
        if server is not None:
            try:
                server.close()
            except OSError:
                pass
        if self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._unlink_socket()

    def _remove_stale_socket(self) -> None:
        try:
            mode = os.stat(self.socket_path).st_mode
        except FileNotFoundError:
            return
        if not stat.S_ISSOCK(mode):
            raise RuntimeError(
                f"control socket path exists and is not a socket: {self.socket_path}"
            )
        os.unlink(self.socket_path)

    def _unlink_socket(self) -> None:
        try:
            os.unlink(self.socket_path)
        except FileNotFoundError:
            pass
        except OSError:
            logger.warning(
                "Could not remove control socket %s", self.socket_path, exc_info=True
            )

    def _run(self) -> None:
        server = self._socket
        if server is None:
            return
        try:
            while not self._stop_event.is_set():
                try:
                    connection, _address = server.accept()
                except socket.timeout:
                    continue
                except OSError:
                    if self._stop_event.is_set():
                        break
                    logger.exception("CAN control socket accept failed")
                    break
                with connection:
                    try:
                        self._serve_connection(connection)
                    except Exception:
                        logger.exception("Control socket request failed")
        finally:
            try:
                server.close()
            except OSError:
                pass
            self._unlink_socket()

    def _serve_connection(self, connection: socket.socket) -> None:
        connection.settimeout(CLIENT_TIMEOUT_SECONDS)
        stream = connection.makefile("rwb")
        try:
            line = stream.readline(MAX_REQUEST_BYTES)
            if not line:
                return
            try:
                request = json.loads(line.decode("utf-8"))
                if not isinstance(request, dict):
                    raise ValueError("request must be a JSON object")
                response = self._handle_request(request)
            except Exception as exc:
                response = {"ok": False, "error": str(exc)}
            stream.write((json.dumps(response) + "\n").encode("utf-8"))
            stream.flush()
        finally:
            stream.close()

    def _handle_request(self, request: dict[str, Any]) -> dict[str, Any]:
        result = self._handler(request)
        return {"ok": True, **result}


def send_control_request(
    socket_path: str,
    request: dict[str, Any],
    *,
    timeout: float = CLIENT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Send one command request and return the decoded response."""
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
