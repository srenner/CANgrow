import logging

from fastapi import FastAPI
from sqlmodel import SQLModel, create_engine
from contextlib import asynccontextmanager
from routers.environment_router import router as environment_router
from routers.environment_history_router import router as environment_history_router
from routers.environment_profile_router import router as environment_profile_router
from routers.environment_target_router import router as environment_target_router
from routers.plant_router import router as plant_router
from routers.live_router import router as live_router
from shared.config import Settings
from fastapi.middleware.cors import CORSMiddleware


logger = logging.getLogger(__name__)

settings = Settings()
engine = create_engine(settings.DATABASE_URL, echo=True, connect_args=settings.CONNECT_ARGS)

def create_db_and_tables():
    SQLModel.metadata.create_all(engine)

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    yield
    logger.info("Shutdown complete")

app = FastAPI(lifespan=lifespan)
app.include_router(environment_router)
app.include_router(environment_history_router)
app.include_router(environment_profile_router)
app.include_router(environment_target_router)
app.include_router(plant_router)

app.include_router(live_router)

origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)
