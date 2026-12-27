"""Telemetry routing from CAN nodes into the environment sinks."""

import logging
from datetime import datetime

from cangrow_service.can import protocol
from cangrow_service.can.registry import NodeRegistry
from cangrow_service.sample import Sample
from cangrow_service.sinks.base import Sink

logger = logging.getLogger(__name__)


class TelemetryRouter:
    """Resolves a node's environment and feeds samples to the sinks."""

    def __init__(self, registry: NodeRegistry, sinks: list[Sink]) -> None:
        self._registry = registry
        self._sinks = sinks
        self._unknown_telemetry_logged: set[int] = set()
        self._unlinked_telemetry_logged: set[int] = set()
        self._sensor_fault_by_node: dict[int, bool] = {}

    def route_environment_telemetry(
        self,
        can_node_id: int,
        decoded: tuple[int, int, int, int, int],
    ) -> None:
        temperature_centi, humidity_centi, gas_kohm, flags, seq = decoded
        node = self._registry.record_telemetry_node(can_node_id)
        if node is None:
            if can_node_id not in self._unknown_telemetry_logged:
                self._unknown_telemetry_logged.add(can_node_id)
                logger.info("Ignoring telemetry from unknown CAN node %d", can_node_id)
            return

        if node.node_type != "environment":
            return

        self._log_sensor_fault(node.id, flags)
        environment_id = self._registry.find_environment_id_for_node(node.id)
        if environment_id is None:
            if node.id not in self._unlinked_telemetry_logged:
                self._unlinked_telemetry_logged.add(node.id)
                logger.info(
                    "CAN node %d (%s) is not linked to an environment; "
                    "telemetry is only logged",
                    can_node_id,
                    node.hardware_uid,
                )
            logger.debug(
                "Unlinked telemetry from node %d: temp=%.2fC humidity=%.2f%% "
                "gas=%dkOhm flags=0x%02X seq=%d",
                can_node_id,
                temperature_centi / 100.0,
                humidity_centi / 100.0,
                gas_kohm,
                flags,
                seq,
            )
            return

        if node.id in self._unlinked_telemetry_logged:
            self._unlinked_telemetry_logged.remove(node.id)
            logger.info(
                "CAN node %d is now linked to environment %d",
                can_node_id,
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

    def _log_sensor_fault(self, node_id: int, flags: int) -> None:
        faulted = bool(flags & protocol.FLAG_SENSOR_FAULT)
        previous = self._sensor_fault_by_node.get(node_id)
        self._sensor_fault_by_node[node_id] = faulted
        if previous is not None and previous != faulted:
            logger.info(
                "CAN node %s sensor fault %s",
                node_id,
                "reported" if faulted else "cleared",
            )
