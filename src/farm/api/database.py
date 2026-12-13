from sqlmodel import Session
from shared.db import build_engine

engine = build_engine()


def get_session():
    with Session(engine) as session:
        yield session
