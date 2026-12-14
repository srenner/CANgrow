"""CANgrow mock data service.

Publishes realistic-looking environment readings over MQTT (or the legacy HTTP
live endpoint with `--sink http`) and persists one aggregated
`EnvironmentHistory` row per environment per minute. One worker thread is
started per environment id so every environment gets its own independent
firehose of samples.

The service owns database creation (see `--init-db`); the API does not create
tables. Real CAN bus RX/TX handling is not implemented yet.

Implementation lives in the `cangrow_service` package; this module stays as the
entry point so `uv run python service.py` keeps working.
"""

from cangrow_service.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
