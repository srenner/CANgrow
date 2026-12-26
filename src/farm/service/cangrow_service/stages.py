"""Background stage deadlines: advances crops when a stage duration elapses."""

import logging
import threading
import time

from sqlalchemy import Engine

from shared.crop_stages import advance_due_stages
from shared.db import open_session

logger = logging.getLogger(__name__)

DEFAULT_STAGE_ADVANCE_INTERVAL_SECONDS = 30.0
JOIN_TIMEOUT_SECONDS = 5.0


class StageAdvancer:
    """Periodically advances crops whose current stage deadline has passed."""

    def __init__(
        self,
        engine: Engine,
        interval_seconds: float = DEFAULT_STAGE_ADVANCE_INTERVAL_SECONDS,
    ) -> None:
        self._engine = engine
        self._interval_seconds = interval_seconds
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._run,
            name="stage-advancer",
            daemon=True,
        )

    def start(self) -> None:
        self._thread.start()

    def stop(self, timeout: float = JOIN_TIMEOUT_SECONDS) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout)
            if self._thread.is_alive():
                logger.warning(
                    "Stage advancer still running after %.1fs", timeout
                )

    def _tick(self) -> None:
        try:
            with open_session(self._engine) as session:
                transitions = advance_due_stages(session, int(time.time() * 1000))
                if transitions:
                    session.commit()
                    logger.info(
                        "Auto-advanced %d crop stage%s",
                        transitions,
                        "" if transitions == 1 else "s",
                    )
        except Exception:
            logger.exception("Stage advance tick failed")

    def _run(self) -> None:
        while not self._stop.is_set():
            self._tick()
            if self._stop.wait(self._interval_seconds):
                return
