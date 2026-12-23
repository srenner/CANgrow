"""Shared database engine and schema bootstrap.

The service owns database creation: it calls :func:`bootstrap_database` before
starting its workers, and the API assumes the schema already exists.
"""

import logging
from pathlib import Path

from sqlalchemy import Engine, event
from sqlmodel import Session, SQLModel, create_engine

import shared.models  # noqa: F401  register table models with SQLModel.metadata
from shared.config import Settings

logger = logging.getLogger(__name__)

BUSY_TIMEOUT_MS = 5000


def build_engine(settings: Settings | None = None) -> Engine:
    """Create the shared engine with the pragmas both apps need."""
    settings = settings or Settings()
    engine = create_engine(settings.DATABASE_URL, connect_args=settings.CONNECT_ARGS)

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()

    return engine


def bootstrap_database(engine: Engine) -> None:
    """Create the database file and tables if they do not exist.

    Safe to call repeatedly. Enables WAL so the API can read while the service
    writes history rows.
    """
    database = engine.url.database
    if database and database != ":memory:":
        Path(database).parent.mkdir(parents=True, exist_ok=True)

    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode=WAL")

    SQLModel.metadata.create_all(engine)
    logger.info("Database ready at %s", engine.url)


def open_session(engine: Engine) -> Session:
    """Short-lived session helper for callers that write outside FastAPI."""
    return Session(engine)
