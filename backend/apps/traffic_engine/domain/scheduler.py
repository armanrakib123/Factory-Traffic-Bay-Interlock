from __future__ import annotations

from datetime import datetime

from .enums import Direction, PhaseGroup, VehicleType
from .models import JunctionDomainState, QueuedVehicle
from .scoring import PhaseScoreBreakdown, score_phase


class TrafficScheduler:
    """Deterministic traffic phase scheduler using Queue + Priority + Wait + Starvation."""

    def get_phase_scores(
        self,
        state: JunctionDomainState,
        now: datetime,
    ) -> dict[PhaseGroup, PhaseScoreBreakdown]:
        return {
            PhaseGroup.NORTH_SOUTH: score_phase(PhaseGroup.NORTH_SOUTH, state.queues, now),
            PhaseGroup.EAST_WEST: score_phase(PhaseGroup.EAST_WEST, state.queues, now),
        }

    def select_emergency_phase(self, state: JunctionDomainState) -> PhaseGroup | None:
        """Selects the phase with the earliest arriving active EMERGENCY vehicle (FIFO)."""
        emergencies: list[tuple[datetime, int, PhaseGroup]] = []
        for direction, queue in state.queues.items():
            for vehicle in queue:
                if vehicle.vehicle_type == VehicleType.EMERGENCY:
                    emergencies.append(
                        (vehicle.arrived_at, vehicle.sequence_no, PhaseGroup.from_direction(direction))
                    )
        if not emergencies:
            return None
        emergencies.sort(key=lambda item: (item[0], item[1], item[2].value))
        return emergencies[0][2]

    def select_next_phase(
        self,
        state: JunctionDomainState,
        now: datetime,
    ) -> PhaseGroup | None:
        emergency_phase = self.select_emergency_phase(state)
        if emergency_phase is not None:
            return emergency_phase

        scores = self.get_phase_scores(state, now)
        ns = scores[PhaseGroup.NORTH_SOUTH]
        ew = scores[PhaseGroup.EAST_WEST]

        if ns.total_queue_size == 0 and ew.total_queue_size == 0:
            return None

        if ns.total_queue_size > 0 and ew.total_queue_size == 0:
            return PhaseGroup.NORTH_SOUTH
        if ew.total_queue_size > 0 and ns.total_queue_size == 0:
            return PhaseGroup.EAST_WEST

        if ns.total_score > ew.total_score:
            return PhaseGroup.NORTH_SOUTH
        if ew.total_score > ns.total_score:
            return PhaseGroup.EAST_WEST

        # Deterministic tie-breaker: retain active phase to prevent unnecessary clearance churn
        if state.active_phase in (PhaseGroup.NORTH_SOUTH, PhaseGroup.EAST_WEST):
            return state.active_phase
        return PhaseGroup.NORTH_SOUTH
