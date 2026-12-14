import asyncio
import logging

from fastapi import FastAPI
from contextlib import asynccontextmanager, suppress
from routers import live_router as live_routes
from routers.environment_router import router as environment_router
from routers.crop_router import router as crop_router
from routers.environment_history_router import router as environment_history_router
from routers.environment_profile_router import router as environment_profile_router
from routers.environment_target_router import router as environment_target_router
from routers.plant_router import router as plant_router
from routers.live_router import router as live_router
from routers.node_rate_router import router as node_rate_router
from routers.system_router import router as system_router
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

import mqtt_bridge
from shared.config import Settings


logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Farm API starting; schema is owned by the CAN service")
    settings = Settings()
    mqtt_task: asyncio.Task[None] | None = None
    if settings.MQTT_ENABLED:
        mqtt_task = asyncio.create_task(mqtt_bridge.run(live_routes.ingest))
    else:
        logger.info("MQTT is disabled; live readings must arrive over HTTP POST")
    try:
        yield
    finally:
        if mqtt_task is not None:
            mqtt_task.cancel()
            with suppress(asyncio.CancelledError):
                await mqtt_task
        logger.info("Shutdown complete")

app = FastAPI(lifespan=lifespan)
app.include_router(environment_router)
app.include_router(crop_router)
app.include_router(environment_history_router)
app.include_router(environment_profile_router)
app.include_router(environment_target_router)
app.include_router(plant_router)

app.include_router(live_router)
app.include_router(node_rate_router)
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
