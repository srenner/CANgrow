"""SocketCAN transport for the farm-side CAN worker."""

import fcntl
import logging
import socket
import struct
import time
from typing import Protocol

import can

logger = logging.getLogger(__name__)

DEFAULT_RECV_TIMEOUT_SECONDS = 0.1
RECONNECT_INTERVAL_SECONDS = 2.0
FAILURE_LOG_INTERVAL_SECONDS = 60.0
SIOCGIFFLAGS = 0x8913
IFF_UP = 0x1


def interface_is_up(channel: str) -> bool:
    """Return whether the named network interface exists and has IFF_UP."""
    try:
        socket.if_nametoindex(channel)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            request = struct.pack("16sH", channel.encode()[:15], 0)
            response = fcntl.ioctl(sock.fileno(), SIOCGIFFLAGS, request)
            flags = struct.unpack("16sH", response)[1]
    except OSError:
        return False
    return bool(flags & IFF_UP)


class CanTransport(Protocol):
    def send(self, can_id: int, data: bytes) -> bool: ...

    def receive(self, timeout: float = DEFAULT_RECV_TIMEOUT_SECONDS):
        """Return ``(can_id, data)`` or ``None`` when nothing arrived."""

    def close(self) -> None: ...


class SocketCanTransport:
    """Thin wrapper around python-can for a classic CAN SocketCAN interface.

    The interface must already be up with its bitrate configured (for example
    ``ip link set can0 up type can bitrate 500000``).  python-can does not own
    bit timing here; the kernel does.
    """

    def __init__(
        self,
        channel: str,
        interface: str = "socketcan",
        *,
        receive_timeout: float = DEFAULT_RECV_TIMEOUT_SECONDS,
    ) -> None:
        self.channel = channel
        self.interface = interface
        self.receive_timeout = receive_timeout
        self._bus: can.BusABC | None = None
        self._last_open_attempt = 0.0
        self._last_error_log: float | None = None
        self.tx_errors = 0
        self.rx_errors = 0
        self._try_open()

    def _warn_limited(self, message: str, *args: object) -> None:
        now = time.monotonic()
        if (
            self._last_error_log is None
            or now - self._last_error_log >= FAILURE_LOG_INTERVAL_SECONDS
        ):
            logger.warning(message, *args)
            self._last_error_log = now

    def _try_open(self) -> bool:
        if self._bus is not None:
            return True
        self._last_open_attempt = time.monotonic()
        if not interface_is_up(self.channel):
            self._warn_limited(
                "CAN interface %s:%s unavailable (missing or down)",
                self.interface,
                self.channel,
            )
            return False
        try:
            self._bus = can.Bus(interface=self.interface, channel=self.channel)
        except (can.CanError, OSError, ValueError) as exc:
            self._bus = None
            self._warn_limited(
                "CAN interface %s:%s unavailable: %s",
                self.interface,
                self.channel,
                exc,
            )
            return False
        logger.info("CAN interface %s:%s opened", self.interface, self.channel)
        self._last_error_log = None
        return True

    def _drop_bus(self) -> None:
        bus = self._bus
        self._bus = None
        if bus is None:
            return
        try:
            bus.shutdown()
        except Exception:
            logger.warning("Error closing CAN bus %s", self.channel, exc_info=True)

    def is_connected(self) -> bool:
        """Whether the configured CAN interface exists, is up, and is open."""
        return self._bus is not None and interface_is_up(self.channel)

    def send(self, can_id: int, data: bytes) -> bool:
        if self._bus is None:
            return False
        message = can.Message(
            arbitration_id=can_id,
            data=bytes(data),
            is_extended_id=True,
        )
        try:
            self._bus.send(message)
            return True
        except (can.CanError, OSError, ValueError) as exc:
            self.tx_errors += 1
            self._warn_limited(
                "CAN send failed on %s (id=0x%08X, total tx errors=%d): %s",
                self.channel,
                can_id,
                self.tx_errors,
                exc,
            )
            self._drop_bus()
            return False

    def receive(self, timeout: float = DEFAULT_RECV_TIMEOUT_SECONDS):
        if self._bus is None:
            if time.monotonic() - self._last_open_attempt >= RECONNECT_INTERVAL_SECONDS:
                self._try_open()
            if self._bus is None:
                time.sleep(
                    timeout if timeout is not None else DEFAULT_RECV_TIMEOUT_SECONDS
                )
                return None
        try:
            message = self._bus.recv(timeout=timeout)
        except (can.CanError, OSError) as exc:
            self.rx_errors += 1
            self._warn_limited(
                "CAN receive failed on %s (total rx errors=%d): %s",
                self.channel,
                self.rx_errors,
                exc,
            )
            self._drop_bus()
            return None
        if message is None:
            return None
        if not message.is_extended_id:
            return None
        return message.arbitration_id, bytes(message.data)

    def close(self) -> None:
        self._drop_bus()
