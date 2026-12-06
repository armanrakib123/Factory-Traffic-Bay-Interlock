from __future__ import annotations

from apps.junctions.models import (
    Junction,
    JunctionState,
    VehicleQueueItem,
    VehicleSequenceTracker,
)
from apps.traffic_engine.domain import (
    ControllerStatus,
    Direction,
    JunctionDomainState,
    PhaseGroup,
    QueuedVehicle,
    SignalState,
    TrafficMode,
    TransitionPhase,
    VehicleType,
)


class PersistenceMapper:
    """Maps between Django ORM persistence models and the pure Python Domain Engine."""

    @staticmethod
    def load_locked(junction_id: str) -> tuple[Junction, JunctionState, JunctionDomainState]:
        try:
            state_model = (
                JunctionState.objects.select_for_update()
                .select_related("junction")
                .get(junction_id=junction_id)
            )
            junction = state_model.junction
        except JunctionState.DoesNotExist:
            junction = Junction.objects.select_for_update().get(id=junction_id)
            state_model, _ = JunctionState.objects.select_for_update().get_or_create(junction=junction)

        queues: dict[Direction, list[QueuedVehicle]] = {d: [] for d in Direction}
        for item in VehicleQueueItem.objects.filter(junction=junction).order_by("arrived_at", "id"):
            direction = Direction(item.direction)
            queues[direction].append(
                QueuedVehicle(
                    vehicle_id=item.vehicle_id,
                    vehicle_type=VehicleType(item.vehicle_type),
                    direction=direction,
                    arrived_at=item.arrived_at,
                    sequence_no=item.sequence_no,
                )
            )

        last_sequences = {
            tracker.vehicle_id: tracker.last_sequence_no
            for tracker in VehicleSequenceTracker.objects.filter(junction=junction)
        }
        state_model._loaded_sequences = dict(last_sequences)  # type: ignore[attr-defined]

        domain_state = JunctionDomainState(
            junction_id=junction.id,
            mode=TrafficMode(state_model.mode),
            desired_signals=SignalState.from_dict(state_model.desired_signals),
            actual_signals=SignalState.from_dict(state_model.actual_signals),
            transition_phase=TransitionPhase(state_model.transition_phase),
            active_phase=PhaseGroup(state_model.active_phase) if state_model.active_phase else None,
            target_phase=PhaseGroup(state_model.target_phase) if state_model.target_phase else None,
            transition_started_at=state_model.transition_started_at,
            transition_deadline=state_model.transition_deadline,
            controller_status=ControllerStatus(state_model.controller_status),
            pending_command_id=state_model.pending_command_id,
            manual_override_phase=(
                PhaseGroup(state_model.manual_override_phase)
                if state_model.manual_override_phase
                else None
            ),
            manual_override_expires_at=state_model.manual_override_expires_at,
            queues=queues,
            last_sequences=last_sequences,
        )
        return junction, state_model, domain_state

    @staticmethod
    def save(
        junction: Junction,
        state_model: JunctionState,
        domain_state: JunctionDomainState,
        sync_queues: bool = True,
    ) -> None:
        state_model.mode = domain_state.mode.value
        state_model.desired_signals = domain_state.desired_signals.to_dict()
        state_model.actual_signals = domain_state.actual_signals.to_dict()
        state_model.transition_phase = domain_state.transition_phase.value
        state_model.active_phase = domain_state.active_phase.value if domain_state.active_phase else None
        state_model.target_phase = domain_state.target_phase.value if domain_state.target_phase else None
        state_model.transition_started_at = domain_state.transition_started_at
        state_model.transition_deadline = domain_state.transition_deadline
        state_model.controller_status = domain_state.controller_status.value
        state_model.pending_command_id = domain_state.pending_command_id
        state_model.manual_override_phase = (
            domain_state.manual_override_phase.value if domain_state.manual_override_phase else None
        )
        state_model.manual_override_expires_at = domain_state.manual_override_expires_at
        state_model.version += 1
        state_model.save()

        if sync_queues:
            desired_vehicles: dict[str, QueuedVehicle] = {}
            for queue in domain_state.queues.values():
                for v in queue:
                    desired_vehicles[v.vehicle_id] = v

            existing_items = {
                item.vehicle_id: item
                for item in VehicleQueueItem.objects.filter(junction=junction)
            }

            to_delete_ids = [
                item.id for vid, item in existing_items.items() if vid not in desired_vehicles
            ]
            if to_delete_ids:
                VehicleQueueItem.objects.filter(id__in=to_delete_ids).delete()

            for vid, qv in desired_vehicles.items():
                if vid in existing_items:
                    item = existing_items[vid]
                    if (
                        item.sequence_no != qv.sequence_no
                        or item.vehicle_type != qv.vehicle_type.value
                        or item.direction != qv.direction.value
                    ):
                        item.sequence_no = qv.sequence_no
                        item.vehicle_type = qv.vehicle_type.value
                        item.direction = qv.direction.value
                        item.save()
                else:
                    VehicleQueueItem.objects.create(
                        junction=junction,
                        vehicle_id=qv.vehicle_id,
                        vehicle_type=qv.vehicle_type.value,
                        direction=qv.direction.value,
                        sequence_no=qv.sequence_no,
                        arrived_at=qv.arrived_at,
                    )

            previous_sequences: dict[str, int] | None = getattr(
                state_model, "_loaded_sequences", None
            )
            if previous_sequences is None:
                previous_sequences = {
                    t.vehicle_id: t.last_sequence_no
                    for t in VehicleSequenceTracker.objects.filter(junction=junction)
                }

            for vid, seq in domain_state.last_sequences.items():
                if previous_sequences.get(vid) != seq:
                    VehicleSequenceTracker.objects.update_or_create(
                        junction=junction,
                        vehicle_id=vid,
                        defaults={"last_sequence_no": seq},
                    )
