"""Allow `python -m cangrow_service` in addition to `python service.py`."""

from cangrow_service.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
