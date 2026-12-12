import logging

from fastapi import FastAPI
from sqlmodel import SQLModel
from contextlib import asynccontextmanager
from database import engine
from routers.environment_router import router as environment_router
from routers.crop_router import router as crop_router
from routers.environment_history_router import router as environment_history_router
from routers.environment_profile_router import router as environment_profile_router
from routers.environment_target_router import router as environment_target_router
from routers.plant_router import router as plant_router
from routers.live_router import router as live_router
from routers.system_router import router as system_router
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware


logger = logging.getLogger(__name__)

def create_db_and_tables():
    SQLModel.metadata.create_all(engine)

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    yield
    logger.info("Shutdown complete")

app = FastAPI(lifespan=lifespan)
app.include_router(environment_router)
app.include_router(crop_router)
app.include_router(environment_history_router)
app.include_router(environment_profile_router)
app.include_router(environment_target_router)
app.include_router(plant_router)

app.include_router(live_router)
app.include_router(system_router)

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

app.add_middleware(GZipMiddleware, minimum_size=1024)
