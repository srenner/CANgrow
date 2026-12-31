import asyncio
import logging

from fastapi import FastAPI
from contextlib import asynccontextmanager, suppress
from routers import live_router as live_routes
from routers.environment_router import router as environment_router
from routers.firmware_router import router as firmware_router
from routers.crop_router import router as crop_router
from routers.crop_type_router import router as crop_type_router
from routers.environment_history_router import router as environment_history_router
from routers.node_router import router as node_router
from routers.plant_router import router as plant_router
from routers.live_router import router as live_router
from routers.system_router import router as system_router
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

import mqtt_bridge
import dashboard_live
from shared.config import Settings


logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Farm API starting; schema is owned by the CAN service")
    dashboard_live.set_event_loop(asyncio.get_running_loop())
    settings = Settings()
    mqtt_task: asyncio.Task[None] | None = None
    if settings.MQTT_ENABLED:
        mqtt_task = asyncio.create_task(
            mqtt_bridge.run(live_routes.ingest, live_routes.ingest_plant)
        )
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
app.include_router(crop_type_router)
app.include_router(environment_history_router)
app.include_router(firmware_router)
app.include_router(node_router)
app.include_router(plant_router)

app.include_router(live_router)
app.include_router(system_router)

origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

PRIVATE_ORIGIN_REGEX = (
    r"^http://(?:cangrow\.local|localhost|127\.0\.0\.1|"
    r"10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}|"
    r"172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})(?::\d+)?$"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=PRIVATE_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.add_middleware(GZipMiddleware, minimum_size=1024)
