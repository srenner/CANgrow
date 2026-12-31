"""Run the service in real SocketCAN mode."""

import logging
import threading

from shared.config import Settings

from cangrow_service.can.control import ControlServer
from cangrow_service.can.node_live import NodeLivePublisher
from cangrow_service.can.registry import NodeRegistry
from cangrow_service.can.router import TelemetryRouter
from cangrow_service.can.tap import CanFrameTap
from cangrow_service.can.transport import SocketCanTransport
from cangrow_service.can.worker import CanWorker
from cangrow_service.config import (
    CAN_FRAMES_PATH,
    CAN_NODE_STATS_PATH,
    NODE_LIVE_PATH,
    ServiceConfig,
)
from cangrow_service.heartbeat import build_service_heartbeat
from cangrow_service.runner import install_signal_handlers, wait_for_shutdown
from cangrow_service.sinks.factory import build_plant_sinks, build_sinks
from cangrow_service.stages import StageAdvancer

logger = logging.getLogger(__name__)


def _control_handler(worker: CanWorker):
    def handle(request: dict) -> dict:
        return worker.execute_command(
            request.get("command"),
            request.get("node_id"),
            request.get("arg", 0),
            interval_ms=request.get("interval_ms"),
            duty=request.get("duty"),
        )

    return handle


def run_can_mode(config: ServiceConfig, engine, settings: Settings) -> int:
    try:
        transport = SocketCanTransport(
            config.can_channel or "",
            config.can_interface,
        )
    except Exception:
        logger.exception(
            "Failed to open CAN interface %s on channel %s",
            config.can_interface,
            config.can_channel,
        )
        engine.dispose()
        return 1

    sinks, destination = build_sinks(config, engine, settings)
    plant_sinks = build_plant_sinks(config, engine, settings)
    all_sinks = [*sinks, *plant_sinks]
    heartbeat = build_service_heartbeat(config, all_sinks, transport.is_connected)
    registry = NodeRegistry(engine)
    router = TelemetryRouter(registry, sinks, plant_sinks)
    api_url = config.api_url.rstrip("/")
    frame_tap = CanFrameTap(
        f"{api_url}{CAN_FRAMES_PATH}",
        node_stats_endpoint=f"{api_url}{CAN_NODE_STATS_PATH}",
    )
    node_live = NodeLivePublisher(f"{api_url}{NODE_LIVE_PATH}", registry)
    worker = CanWorker(
        transport, registry, router, tap=frame_tap, engine=engine
    )
    stop_event = threading.Event()
    install_signal_handlers(stop_event)
    stage_advancer = StageAdvancer(engine)
    control_server = ControlServer(
        config.control_socket,
        _control_handler(worker),
        stop_event,
    )
    started_sinks = []
    shutdown_complete = False

    try:
        registry.start()
        stage_advancer.start()
        for sink in all_sinks:
            sink.start()
            started_sinks.append(sink)
        heartbeat.start()
        control_server.start()
        frame_tap.start()
        node_live.start()
        worker_thread = threading.Thread(
            target=worker.run,
            args=(stop_event,),
            name="can-worker",
            daemon=True,
        )
        worker_thread.start()
        logger.info(
            "Bridging CAN %s:%s via %s; control socket %s",
            config.can_interface,
            config.can_channel,
            destination,
            config.control_socket,
        )
        wait_for_shutdown(
            [worker_thread, control_server.thread],
            all_sinks,
            stop_event,
        )
        shutdown_complete = True
    finally:
        stop_event.set()
        heartbeat.close()
        control_server.close()
        frame_tap.close()
        node_live.close()
        registry.close()
        transport.close()
        if not shutdown_complete:
            for sink in started_sinks:
                sink.close()
        stage_advancer.stop()
        engine.dispose()

    return 0
