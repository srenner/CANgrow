from sqlmodel import Session, create_engine
import shared.models  # noqa: F401  register table models with SQLModel.metadata
from shared.config import Settings

settings = Settings()
engine = create_engine(settings.DATABASE_URL, connect_args=settings.CONNECT_ARGS)


def get_session():
    with Session(engine) as session:
        yield session
