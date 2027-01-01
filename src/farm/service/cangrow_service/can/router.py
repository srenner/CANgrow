"""Telemetry routing from CAN nodes into the environment sinks."""

import logging
from datetime import datetime

from cangrow_service.can import protocol
from cangrow_service.can.registry import NodeRegistry, NodeSnapshot
from cangrow_service.sample import PlantSample, Sample
from cangrow_service.sinks.base import PlantSink, Sink

logger = logging.getLogger(__name__)


class TelemetryRouter:
    """Resolves a node's environment or plant and feeds samples to the sinks."""

    def __init__(
        self,
        registry: NodeRegistry,
        sinks: list[Sink],
        plant_sinks: list[PlantSink] | None = None,
    ) -> None:
        self._registry = registry
        self._sinks = sinks
        self._plant_sinks = plant_sinks or []
        self._unknown_telemetry_logged: set[int] = set()
        self._unlinked_environment_logged: set[int] = set()
        self._unlinked_plant_logged: set[int] = set()
        self._sensor_fault_by_node: dict[int, bool] = {}

    def route_telemetry(self, node_id: int, data: bytes) -> int | None:
        node = self._registry.record_telemetry_node(node_id)
        if node is None:
            if node_id not in self._unknown_telemetry_logged:
                self._unknown_telemetry_logged.add(node_id)
                logger.info("Ignoring telemetry from unknown CAN node %d", node_id)
            return None

        if node.node_type == "environment":
            decoded = protocol.decode_telemetry(data)
            if decoded is not None:
                self._route_environment(node, decoded)
        elif node.node_type == "plant":
            decoded = protocol.decode_plant_telemetry(data)
            if decoded is not None:
                self._route_plant(node, decoded)
        return node.id

    def route_environment_telemetry(
        self,
        node_id: int,
        decoded: tuple[int, int, int, int, int],
    ) -> None:
        node = self._registry.record_telemetry_node(node_id)
        if node is None:
            if node_id not in self._unknown_telemetry_logged:
                self._unknown_telemetry_logged.add(node_id)
                logger.info("Ignoring telemetry from unknown CAN node %d", node_id)
            return
        if node.node_type != "environment":
            return
        self._route_environment(node, decoded)

    def route_plant_telemetry(
        self,
        node_id: int,
        decoded: tuple[int, int, int, int, int],
    ) -> None:
        node = self._registry.record_telemetry_node(node_id)
        if node is None:
            if node_id not in self._unknown_telemetry_logged:
                self._unknown_telemetry_logged.add(node_id)
                logger.info("Ignoring telemetry from unknown CAN node %d", node_id)
            return
        if node.node_type != "plant":
            return
        self._route_plant(node, decoded)

    def _route_environment(
        self,
        node: NodeSnapshot,
        decoded: tuple[int, int, int, int, int],
    ) -> None:
        temperature_centi, humidity_centi, gas_kohm, flags, seq = decoded
        node_id = node.node_id
        if node_id is None:
            return

        self._log_sensor_fault(node.id, bool(flags & protocol.FLAG_SENSOR_FAULT))
        environment_id = self._registry.find_environment_id_for_node(node.id)
        if environment_id is None:
            if node.id not in self._unlinked_environment_logged:
                self._unlinked_environment_logged.add(node.id)
                logger.info(
                    "CAN node %d (%s) is not linked to an environment; "
                    "telemetry is only logged",
                    node_id,
                    node.hardware_uid,
                )
            logger.debug(
                "Unlinked telemetry from node %d: temp=%.2fC humidity=%.2f%% "
                "gas=%dkOhm flags=0x%02X seq=%d",
                node_id,
                temperature_centi / 100.0,
                humidity_centi / 100.0,
                gas_kohm,
                flags,
                seq,
            )
            return

        if node.id in self._unlinked_environment_logged:
            self._unlinked_environment_logged.remove(node.id)
            logger.info(
                "CAN node %d is now linked to environment %d",
                node_id,
                environment_id,
            )

        sample = Sample(
            environment_id=environment_id,
            light_status=bool(flags & protocol.FLAG_LIGHT_ON),
            heat_status=bool(flags & protocol.FLAG_HEAT_ON),
            temperature=temperature_centi / 100.0,
            humidity=humidity_centi / 100.0,
            gas=float(gas_kohm),
            captured_at=datetime.now(),
        )
        for sink in self._sinks:
            try:
                sink.on_sample(sample)
            except Exception:
                logger.exception("Sink failed to handle CAN telemetry")

    def _route_plant(
        self,
        node: NodeSnapshot,
        decoded: tuple[int, int, int, int, int],
    ) -> None:
        soil_temperature_centi, moisture_raw, flow_ml_per_min, flags, seq = decoded
        node_id = node.node_id
        if node_id is None:
            return

        sensor_fault = bool(flags & protocol.PLANT_FLAG_SENSOR_FAULT)
        flow_stalled = bool(flags & protocol.PLANT_FLAG_FLOW_STALLED)
        self._log_sensor_fault(node.id, sensor_fault)
        plant_id = self._registry.find_plant_id_for_node(node.id)
        if plant_id is None:
            if node.id not in self._unlinked_plant_logged:
                self._unlinked_plant_logged.add(node.id)
                logger.info(
                    "CAN node %d (%s) is not linked to a plant; "
                    "soil telemetry is only logged",
                    node_id,
                    node.hardware_uid,
                )
            logger.debug(
                "Unlinked plant telemetry from node %d: moisture=%s temp=%.2fC "
                "flow=%dmL/min flags=0x%02X seq=%d",
                node_id,
                moisture_raw,
                soil_temperature_centi / 100.0,
                flow_ml_per_min,
                flags,
                seq,
            )
            return

        if node.id in self._unlinked_plant_logged:
            self._unlinked_plant_logged.remove(node.id)
            logger.info(
                "CAN node %d is now linked to plant %d",
                node_id,
                plant_id,
            )

        sample = PlantSample(
            plant_id=plant_id,
            soil_moisture=None if sensor_fault else float(moisture_raw),
            soil_temperature=(
                None if sensor_fault else soil_temperature_centi / 100.0
            ),
            sensor_fault=sensor_fault,
            flow_stalled=flow_stalled,
            captured_at=datetime.now(),
        )
        for sink in self._plant_sinks:
            try:
                sink.on_sample(sample)
            except Exception:
                logger.exception("Sink failed to handle plant telemetry")

    def _log_sensor_fault(self, node_id: int, faulted: bool) -> None:
        previous = self._sensor_fault_by_node.get(node_id)
        self._sensor_fault_by_node[node_id] = faulted
        if previous is not None and previous != faulted:
            logger.info(
                "CAN node %s sensor fault %s",
                node_id,
                "reported" if faulted else "cleared",
            )
