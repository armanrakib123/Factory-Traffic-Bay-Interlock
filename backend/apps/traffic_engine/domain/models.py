from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .enums import (
    ControllerStatus,
    Direction,
    PhaseGroup,
    SignalColor,
    TrafficMode,
    TransitionPhase,
    VehicleType,
)


@dataclass(frozen=True)
class SignalState:
    NORTH: SignalColor = SignalColor.RED
    SOUTH: SignalColor = SignalColor.RED
    EAST: SignalColor = SignalColor.RED
    WEST: SignalColor = SignalColor.RED

    @classmethod
    def all_red(cls) -> "SignalState":
        return cls()

    @classmethod
    def for_phase(cls, phase: PhaseGroup, color: SignalColor) -> "SignalState":
        if phase == PhaseGroup.NORTH_SOUTH:
            return cls(NORTH=color, SOUTH=color, EAST=SignalColor.RED, WEST=SignalColor.RED)
        return cls(NORTH=SignalColor.RED, SOUTH=SignalColor.RED, EAST=color, WEST=color)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SignalState":
        return cls(
            NORTH=SignalColor(data.get("NORTH", SignalColor.RED.value)),
            SOUTH=SignalColor(data.get("SOUTH", SignalColor.RED.value)),
            EAST=SignalColor(data.get("EAST", SignalColor.RED.value)),
            WEST=SignalColor(data.get("WEST", SignalColor.RED.value)),
        )

    def to_dict(self) -> dict[str, str]:
        return {
            "NORTH": self.NORTH.value,
            "SOUTH": self.SOUTH.value,
            "EAST": self.EAST.value,
            "WEST": self.WEST.value,
        }

    def get(self, direction: Direction) -> SignalColor:
        return getattr(self, direction.value)

    def is_all_red(self) -> bool:
        return (
            self.NORTH == SignalColor.RED
            and self.SOUTH == SignalColor.RED
            and self.EAST == SignalColor.RED
            and self.WEST == SignalColor.RED
        )


@dataclass
class QueuedVehicle:
    vehicle_id: str
    vehicle_type: VehicleType
    direction: Direction
    arrived_at: datetime
    sequence_no: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "vehicle_id": self.vehicle_id,
            "vehicle_type": self.vehicle_type.value,
            "direction": self.direction.value,
            "arrived_at": self.arrived_at.isoformat(),
            "sequence_no": self.sequence_no,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "QueuedVehicle":
        arrived_at_raw = data["arrived_at"]
        arrived_at = (
            datetime.fromisoformat(arrived_at_raw)
            if isinstance(arrived_at_raw, str)
            else arrived_at_raw
        )
        return cls(
            vehicle_id=data["vehicle_id"],
            vehicle_type=VehicleType(data["vehicle_type"]),
            direction=Direction(data["direction"]),
            arrived_at=arrived_at,
            sequence_no=int(data["sequence_no"]),
        )


@dataclass
class AuditEventRecord:
    event_type: str
    description: str
    direction: Direction | None = None
    previous_state: dict[str, Any] = field(default_factory=dict)
    new_state: dict[str, Any] = field(default_factory=dict)


@dataclass
class JunctionDomainState:
    junction_id: str
    mode: TrafficMode = TrafficMode.AUTOMATIC
    desired_signals: SignalState = field(default_factory=SignalState.all_red)
    actual_signals: SignalState = field(default_factory=SignalState.all_red)
    transition_phase: TransitionPhase = TransitionPhase.IDLE_ALL_RED
    active_phase: PhaseGroup | None = None
    target_phase: PhaseGroup | None = None
    transition_started_at: datetime | None = None
    transition_deadline: datetime | None = None
    controller_status: ControllerStatus = ControllerStatus.ONLINE
    pending_command_id: str | None = None
    manual_override_phase: PhaseGroup | None = None
    manual_override_expires_at: datetime | None = None
    queues: dict[Direction, list[QueuedVehicle]] = field(
        default_factory=lambda: {d: [] for d in Direction}
    )
    last_sequences: dict[str, int] = field(default_factory=dict)

    def snapshot_summary(self) -> dict[str, Any]:
        return {
            "mode": self.mode.value,
            "transition_phase": self.transition_phase.value,
            "active_phase": self.active_phase.value if self.active_phase else None,
            "target_phase": self.target_phase.value if self.target_phase else None,
            "desired_signals": self.desired_signals.to_dict(),
            "actual_signals": self.actual_signals.to_dict(),
            "controller_status": self.controller_status.value,
            "pending_command_id": self.pending_command_id,
            "queue_counts": {d.value: len(self.queues[d]) for d in Direction},
        }
