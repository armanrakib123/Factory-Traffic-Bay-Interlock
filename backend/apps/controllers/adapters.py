from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass

from apps.controllers.models import ControllerCommand
from apps.junctions.models import Junction, JunctionState
from apps.traffic_engine.domain import (
    ControllerAckStatus,
    ControllerStatus,
    JunctionDomainState,
    SignalState,
)


@dataclass
class DispatchAction:
    command: ControllerCommand
    auto_ack_delay_ms: int | None = None
    auto_response_status: ControllerAckStatus | None = None
    auto_response_reason: str = ""
    schedule_timeout: bool = True


class PlcControllerAdapter(ABC):
    @abstractmethod
    def dispatch(
        self,
        junction: Junction,
        state_model: JunctionState,
        domain_state: JunctionDomainState,
        desired_signals: SignalState,
        reason: str,
    ) -> DispatchAction:
        raise NotImplementedError


class SimulatedPlcController(PlcControllerAdapter):
    """Simulates a physical PLC signal controller with ACK/NACK/OFFLINE/DELAYED_ACK modes."""

    def dispatch(
        self,
        junction: Junction,
        state_model: JunctionState,
        domain_state: JunctionDomainState,
        desired_signals: SignalState,
        reason: str,
    ) -> DispatchAction:
        # Supersede any prior pending commands so stale ACKs are safely ignored
        if domain_state.pending_command_id is not None:
            ControllerCommand.objects.filter(
                junction=junction,
                status="PENDING",
            ).update(status="SUPERSEDED")

        command_id = f"cmd-{uuid.uuid4().hex[:12]}"
        command = ControllerCommand.objects.create(
            command_id=command_id,
            junction=junction,
            desired_signals=desired_signals.to_dict(),
            reason=reason,
            status="PENDING",
        )

        domain_state.pending_command_id = command_id
        domain_state.controller_status = ControllerStatus.PENDING

        sim_mode = state_model.plc_simulation_mode
        delay_ms = max(int(state_model.plc_ack_delay_ms or 150), 20)

        if sim_mode == "OFFLINE":
            return DispatchAction(
                command=command,
                auto_ack_delay_ms=10,
                auto_response_status=ControllerAckStatus.OFFLINE,
                auto_response_reason="Simulated PLC controller is OFFLINE.",
                schedule_timeout=False,
            )

        if sim_mode == "NACK_NEXT":
            state_model.plc_simulation_mode = "MANUAL_HOLD"
            state_model.save(update_fields=["plc_simulation_mode", "updated_at"])
            return DispatchAction(
                command=command,
                auto_ack_delay_ms=10,
                auto_response_status=ControllerAckStatus.NACK,
                auto_response_reason="Simulated PLC rejected command (NACK_NEXT).",
                schedule_timeout=False,
            )

        if sim_mode == "AUTO_ACK":
            return DispatchAction(
                command=command,
                auto_ack_delay_ms=delay_ms,
                auto_response_status=ControllerAckStatus.ACK,
                auto_response_reason="Simulated PLC executed signal update.",
                schedule_timeout=True,
            )

        if sim_mode == "DELAYED_ACK":
            return DispatchAction(
                command=command,
                auto_ack_delay_ms=max(delay_ms, 2000),
                auto_response_status=ControllerAckStatus.ACK,
                auto_response_reason="Simulated PLC delayed ACK executed.",
                schedule_timeout=True,
            )

        # MANUAL_HOLD: stays PENDING until POST /api/controller/ack or ACK timeout
        return DispatchAction(
            command=command,
            auto_ack_delay_ms=None,
            auto_response_status=None,
            schedule_timeout=True,
        )
