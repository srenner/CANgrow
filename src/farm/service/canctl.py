"""CLI entry point for sending commands to the running CAN service.

This  connects to the service's local Unix control socket 
(default /tmp/cangrow-control.sock), sends one JSON
request line (command, CAN node ID, arg), and prints the service's JSON reply.
"""

from cangrow_service.can_cli import main

if __name__ == "__main__":
    # Invoked as `uv run python canctl.py identify 1` from src/farm/service/.
    raise SystemExit(main())
