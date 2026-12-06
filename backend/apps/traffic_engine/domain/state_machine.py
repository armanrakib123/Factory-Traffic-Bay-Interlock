from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .enums import (
    CommandIntent,
    ControllerAckStatus,
    ControllerStatus,
    Direction,
    EventType,
    PhaseGroup,
    SignalColor,
    TrafficMode,
    TransitionPhase,
    VehicleType,
)
from .exceptions import (
    ArbitrationRejectedError,
    QueueUnderflowError,
    StaleSequenceError,
)
from .models import AuditEventRecord, JunctionDomainState, QueuedVehicle, SignalState
from .safety_validator import SafetyValidator
from .scheduler import TrafficScheduler

YELLOW_DURATION_SECONDS = 5
ALL_RED_DURATION_SECONDS = 2
MANUAL_OVERRIDE_TIMEOUT_SECONDS = 300


@dataclass
class EngineResult:
    state: JunctionDomainState
    emitted_command_signals: SignalState | None = None
    emitted_command_reason: str | None = None
    schedule_deadline: datetime | None = None
    audit_records: list[AuditEventRecord] = field(default_factory=list)


class TrafficStateMachine:
    """Framework-agnostic traffic signal state machine enforcing hard safety invariants."""

    def __init__(
        self,
        validator: SafetyValidator | None = None,
        scheduler: TrafficScheduler | None = None,
        yellow_seconds: int = YELLOW_DURATION_SECONDS,
        all_red_seconds: int = ALL_RED_DURATION_SECONDS,
        manual_override_seconds: int = MANUAL_OVERRIDE_TIMEOUT_SECONDS,
    ) -> None:
        self.validator = validator or SafetyValidator()
        self.scheduler = scheduler or TrafficScheduler()
        self.yellow_seconds = yellow_seconds
        self.all_red_seconds = all_red_seconds
        self.manual_override_seconds = manual_override_seconds

    def ingest_telemetry(
        self,
        state: JunctionDomainState,
        event_id: str,
        vehicle_id: str,
        vehicle_type: VehicleType,
        direction: Direction,
        event_type: EventType,
        sequence_no: int,
        timestamp: datetime,
        now: datetime,
    ) -> EngineResult:
        previous_snapshot = state.snapshot_summary()
        last_seq = state.last_sequences.get(vehicle_id, 0)
        if sequence_no <= last_seq:
            raise StaleSequenceError(
                f"Stale or out-of-order sequence_no={sequence_no} for vehicle '{vehicle_id}' "
                f"(last processed sequence_no={last_seq})."
            )

        audit_records: list[AuditEventRecord] = []

        if event_type == EventType.VEHICLE_ARRIVED:
            existing = next(
                (v for v in state.queues[direction] if v.vehicle_id == vehicle_id),
                None,
            )
            if existing is None:
                state.queues[direction].append(
                    QueuedVehicle(
                        vehicle_id=vehicle_id,
                        vehicle_type=vehicle_type,
                        direction=direction,
                        arrived_at=timestamp,
                        sequence_no=sequence_no,
                    )
                )
            else:
                existing.sequence_no = sequence_no
                existing.vehicle_type = vehicle_type
            state.last_sequences[vehicle_id] = sequence_no
            audit_records.append(
                AuditEventRecord(
                    event_type="VEHICLE_ARRIVED",
                    direction=direction,
                    description=(
                        f"{vehicle_type.value} '{vehicle_id}' arrived on {direction.value} "
                        f"(event_id={event_id}, seq={sequence_no})."
                    ),
                    previous_state=previous_snapshot,
                    new_state=state.snapshot_summary(),
                )
            )
        elif event_type == EventType.VEHICLE_CLEARED:
            queue = state.queues[direction]
            if not queue:
                raise QueueUnderflowError(
                    f"Cannot clear vehicle '{vehicle_id}' on {direction.value}: queue is already 0."
                )
            idx = next(
                (i for i, v in enumerate(queue) if v.vehicle_id == vehicle_id),
                None,
            )
            if idx is None:
                raise QueueUnderflowError(
                    f"Cannot clear vehicle '{vehicle_id}' on {direction.value}: vehicle not found in queue."
                )
            queue.pop(idx)
            state.last_sequences[vehicle_id] = sequence_no
            audit_records.append(
                AuditEventRecord(
                    event_type="VEHICLE_CLEARED",
                    direction=direction,
                    description=(
                        f"{vehicle_type.value} '{vehicle_id}' cleared {direction.value} "
                        f"(event_id={event_id}, seq={sequence_no})."
                    ),
                    previous_state=previous_snapshot,
                    new_state=state.snapshot_summary(),
                )
            )

        step_result = self.evaluate_and_step(state, now)
        step_result.audit_records = audit_records + step_result.audit_records
        return step_result

    def handle_command(
        self,
        state: JunctionDomainState,
        intent: CommandIntent,
        direction: Direction | None,
        now: datetime,
    ) -> EngineResult:
        previous_snapshot = state.snapshot_summary()
        audit_records: list[AuditEventRecord] = []

        if intent == CommandIntent.MANUAL_GREEN_REQUEST:
            if direction is None:
                raise ArbitrationRejectedError("MANUAL_GREEN_REQUEST requires a target direction.")
            if state.mode == TrafficMode.EMERGENCY:
                raise ArbitrationRejectedError(
                    "Manual override rejected: active EMERGENCY preemption has priority."
                )
            if state.mode == TrafficMode.DEGRADED:
                raise ArbitrationRejectedError(
                    "Manual override rejected: junction is in DEGRADED / FAIL_SAFE mode."
                )
            if state.controller_status == ControllerStatus.OFFLINE:
                raise ArbitrationRejectedError(
                    "Manual override rejected: controller is OFFLINE."
                )

            requested_phase = PhaseGroup.from_direction(direction)
            if (
                state.mode == TrafficMode.MANUAL
                and state.manual_override_phase is not None
                and state.manual_override_phase != requested_phase
            ):
                raise ArbitrationRejectedError(
                    f"Conflicting manual override rejected: {state.manual_override_phase.value} "
                    "is already locked. Issue RETURN_TO_AUTOMATIC first."
                )

            if (
                state.transition_phase in (TransitionPhase.YELLOW, TransitionPhase.ALL_RED)
                and state.target_phase is not None
                and state.target_phase != requested_phase
            ):
                raise ArbitrationRejectedError(
                    f"Clearance transition to {state.target_phase.value} already in progress."
                )

            state.mode = TrafficMode.MANUAL
            state.manual_override_phase = requested_phase
            state.manual_override_expires_at = now + timedelta(seconds=self.manual_override_seconds)
            audit_records.append(
                AuditEventRecord(
                    event_type="MANUAL_GREEN_REQUEST",
                    direction=direction,
                    description=(
                        f"Operator activated MANUAL override for {requested_phase.value} "
                        f"(expires in {self.manual_override_seconds}s)."
                    ),
                    previous_state=previous_snapshot,
                    new_state=state.snapshot_summary(),
                )
            )
            step_result = self.evaluate_and_step(state, now)
            step_result.audit_records = audit_records + step_result.audit_records
            return step_result

        if intent == CommandIntent.RETURN_TO_AUTOMATIC:
            if state.mode == TrafficMode.EMERGENCY:
                raise ArbitrationRejectedError(
                    "Cannot return to AUTOMATIC while EMERGENCY vehicles remain in queue."
                )
            if state.mode == TrafficMode.DEGRADED:
                raise ArbitrationRejectedError(
                    "Cannot return to AUTOMATIC while DEGRADED; reconcile controller first."
                )
            state.mode = TrafficMode.AUTOMATIC
            state.manual_override_phase = None
            state.manual_override_expires_at = None
            audit_records.append(
                AuditEventRecord(
                    event_type="RETURN_TO_AUTOMATIC",
                    description="Operator returned junction to AUTOMATIC scheduling mode.",
                    previous_state=previous_snapshot,
                    new_state=state.snapshot_summary(),
                )
            )
            step_result = self.evaluate_and_step(state, now)
            step_result.audit_records = audit_records + step_result.audit_records
            return step_result

        if intent == CommandIntent.RESET_FAIL_SAFE:
            if state.controller_status == ControllerStatus.OFFLINE:
                raise ArbitrationRejectedError(
                    "Cannot reset fail-safe while controller is OFFLINE."
                )
            state.desired_signals = SignalState.all_red()
            state.transition_phase = TransitionPhase.IDLE_ALL_RED
            state.active_phase = None
            state.target_phase = None
            state.transition_started_at = None
            state.transition_deadline = None
            audit_records.append(
                AuditEventRecord(
                    event_type="RESET_FAIL_SAFE",
                    description="Operator requested controller ALL_RED reconciliation to exit DEGRADED mode.",
                    previous_state=previous_snapshot,
                    new_state=state.snapshot_summary(),
                )
            )
            return EngineResult(
                state=state,
                emitted_command_signals=SignalState.all_red(),
                emitted_command_reason="FAIL_SAFE_RECONCILIATION_ALL_RED",
                audit_records=audit_records,
            )

        raise ArbitrationRejectedError(f"Unsupported command intent: {intent}")

    def evaluate_and_step(self, state: JunctionDomainState, now: datetime) -> EngineResult:
        audit_records: list[AuditEventRecord] = []

        # 1. Fail-safe lock when DEGRADED or OFFLINE
        if state.mode == TrafficMode.DEGRADED or state.controller_status == ControllerStatus.OFFLINE:
            if not state.desired_signals.is_all_red():
                prev = state.snapshot_summary()
                state.desired_signals = SignalState.all_red()
                state.transition_phase = TransitionPhase.IDLE_ALL_RED
                state.transition_deadline = None
                state.target_phase = None
                audit_records.append(
                    AuditEventRecord(
                        event_type="FAIL_SAFE_ALL_RED",
                        description="DEGRADED/OFFLINE fail-safe enforced: desired signals forced to ALL_RED.",
                        previous_state=prev,
                        new_state=state.snapshot_summary(),
                    )
                )
                return EngineResult(
                    state=state,
                    emitted_command_signals=SignalState.all_red(),
                    emitted_command_reason="FAIL_SAFE_ALL_RED",
                    audit_records=audit_records,
                )
            return EngineResult(state=state, audit_records=audit_records)

        # 2. Check manual override expiration
        if (
            state.mode == TrafficMode.MANUAL
            and state.manual_override_expires_at is not None
            and now >= state.manual_override_expires_at
        ):
            prev = state.snapshot_summary()
            state.mode = TrafficMode.AUTOMATIC
            state.manual_override_phase = None
            state.manual_override_expires_at = None
            audit_records.append(
                AuditEventRecord(
                    event_type="MANUAL_OVERRIDE_EXPIRED",
                    description="Manual override TTL expired; reverted to AUTOMATIC mode.",
                    previous_state=prev,
                    new_state=state.snapshot_summary(),
                )
            )

        # 3. Emergency preemption check (overrides AUTOMATIC and MANUAL)
        emergency_phase = self.scheduler.select_emergency_phase(state)
        if emergency_phase is not None:
            if state.mode != TrafficMode.EMERGENCY:
                prev = state.snapshot_summary()
                state.mode = TrafficMode.EMERGENCY
                state.manual_override_phase = None
                state.manual_override_expires_at = None
                audit_records.append(
                    AuditEventRecord(
                        event_type="EMERGENCY_PREEMPTION",
                        description=(
                            f"EMERGENCY preemption activated for {emergency_phase.value}."
                        ),
                        previous_state=prev,
                        new_state=state.snapshot_summary(),
                    )
                )
            desired_target: PhaseGroup | None = emergency_phase
        else:
            if state.mode == TrafficMode.EMERGENCY:
                prev = state.snapshot_summary()
                state.mode = TrafficMode.AUTOMATIC
                audit_records.append(
                    AuditEventRecord(
                        event_type="EMERGENCY_CLEARED",
                        description="All emergency vehicles cleared; restored AUTOMATIC mode.",
                        previous_state=prev,
                        new_state=state.snapshot_summary(),
                    )
                )
            if state.mode == TrafficMode.MANUAL:
                desired_target = state.manual_override_phase
            else:
                desired_target = self.scheduler.select_next_phase(state, now)

        if desired_target is None:
            return EngineResult(state=state, audit_records=audit_records)

        # 4. If mid-clearance, update target_phase without skipping YELLOW -> ALL_RED
        if state.transition_phase in (TransitionPhase.YELLOW, TransitionPhase.ALL_RED):
            state.target_phase = desired_target
            return EngineResult(
                state=state,
                schedule_deadline=state.transition_deadline,
                audit_records=audit_records,
            )

        # 5. If IDLE_ALL_RED, transition directly to GREEN for desired_target
        if state.transition_phase == TransitionPhase.IDLE_ALL_RED:
            return self._activate_green(state, desired_target, now, audit_records)

        # 6. If currently GREEN on a different phase, initiate mandatory YELLOW (5s) -> ALL_RED (2s)
        if state.transition_phase == TransitionPhase.GREEN and state.active_phase != desired_target:
            return self._begin_yellow_clearance(state, desired_target, now, audit_records)

        return EngineResult(state=state, audit_records=audit_records)

    def advance_timer(self, state: JunctionDomainState, now: datetime) -> EngineResult:
        audit_records: list[AuditEventRecord] = []

        if state.mode == TrafficMode.DEGRADED or state.controller_status == ControllerStatus.OFFLINE:
            state.transition_deadline = None
            return EngineResult(state=state, audit_records=audit_records)

        if (
            state.transition_deadline is not None
            and (state.transition_deadline - now).total_seconds() > 0.1
        ):
            return EngineResult(
                state=state,
                schedule_deadline=state.transition_deadline,
                audit_records=audit_records,
            )

        if state.transition_phase == TransitionPhase.YELLOW:
            prev = state.snapshot_summary()
            next_signals = SignalState.all_red()
            self.validator.validate_transition(
                state.desired_signals,
                state.transition_phase,
                next_signals,
                TransitionPhase.ALL_RED,
            )
            state.desired_signals = next_signals
            state.transition_phase = TransitionPhase.ALL_RED
            state.active_phase = None
            state.transition_started_at = now
            state.transition_deadline = now + timedelta(seconds=self.all_red_seconds)
            audit_records.append(
                AuditEventRecord(
                    event_type="TRANSITION_ALL_RED",
                    description=(
                        f"YELLOW clearance finished; entered mandatory ALL_RED ({self.all_red_seconds}s) "
                        f"before {state.target_phase.value if state.target_phase else 'NEXT'}."
                    ),
                    previous_state=prev,
                    new_state=state.snapshot_summary(),
                )
            )
            return EngineResult(
                state=state,
                emitted_command_signals=next_signals,
                emitted_command_reason="MANDATORY_ALL_RED_CLEARANCE",
                schedule_deadline=state.transition_deadline,
                audit_records=audit_records,
            )

        if state.transition_phase == TransitionPhase.ALL_RED:
            # Safety Invariant #4: Never activate GREEN if physical PLC has not confirmed ALL_RED
            if state.pending_command_id is not None or not state.actual_signals.is_all_red():
                if (
                    state.controller_status == ControllerStatus.PENDING
                    and state.desired_signals.is_all_red()
                ):
                    # Hold safely in ALL_RED while awaiting in-flight PLC ACK (bounded by ACK timeout)
                    next_check = now + timedelta(seconds=1)
                    return EngineResult(
                        state=state,
                        schedule_deadline=next_check,
                        audit_records=audit_records,
                    )

                prev = state.snapshot_summary()
                state.mode = TrafficMode.DEGRADED
                state.controller_status = ControllerStatus.DEGRADED
                state.transition_phase = TransitionPhase.IDLE_ALL_RED
                state.transition_deadline = None
                state.active_phase = None
                state.target_phase = None
                state.desired_signals = SignalState.all_red()
                audit_records.append(
                    AuditEventRecord(
                        event_type="CLEARANCE_DIVERGENCE_FAIL_SAFE",
                        description=(
                            "PLC did not confirm ALL_RED clearance before deadline "
                            f"(pending_cmd={state.pending_command_id}). Entered DEGRADED / FAIL_SAFE."
                        ),
                        previous_state=prev,
                        new_state=state.snapshot_summary(),
                    )
                )
                return EngineResult(
                    state=state,
                    emitted_command_signals=SignalState.all_red(),
                    emitted_command_reason="CLEARANCE_DIVERGENCE_FAIL_SAFE",
                    audit_records=audit_records,
                )

            emergency_phase = self.scheduler.select_emergency_phase(state)
            if emergency_phase is not None:
                state.mode = TrafficMode.EMERGENCY
                target = emergency_phase
            elif state.mode == TrafficMode.MANUAL and state.manual_override_phase is not None:
                target = state.manual_override_phase
            else:
                target = state.target_phase or self.scheduler.select_next_phase(state, now)

            if target is None:
                prev = state.snapshot_summary()
                state.transition_phase = TransitionPhase.IDLE_ALL_RED
                state.transition_started_at = None
                state.transition_deadline = None
                state.target_phase = None
                audit_records.append(
                    AuditEventRecord(
                        event_type="TRANSITION_IDLE_ALL_RED",
                        description="ALL_RED clearance finished with no pending target; settled in IDLE_ALL_RED.",
                        previous_state=prev,
                        new_state=state.snapshot_summary(),
                    )
                )
                return EngineResult(state=state, audit_records=audit_records)

            return self._activate_green(state, target, now, audit_records)

        return EngineResult(state=state, audit_records=audit_records)

    def handle_controller_ack(
        self,
        state: JunctionDomainState,
        command_id: str,
        command_desired_signals: SignalState,
        status: ControllerAckStatus,
        reason: str = "",
    ) -> EngineResult:
        audit_records: list[AuditEventRecord] = []
        previous_snapshot = state.snapshot_summary()

        # Stale/superseded command ACKs must never overwrite newer state
        if state.pending_command_id != command_id:
            audit_records.append(
                AuditEventRecord(
                    event_type="CONTROLLER_STALE_ACK_IGNORED",
                    description=(
                        f"Ignored {status.value} for superseded/unknown command_id='{command_id}' "
                        f"(current pending='{state.pending_command_id}')."
                    ),
                    previous_state=previous_snapshot,
                    new_state=state.snapshot_summary(),
                )
            )
            return EngineResult(state=state, audit_records=audit_records)

        if status == ControllerAckStatus.ACK:
            self.validator.validate_signals(command_desired_signals)
            state.actual_signals = command_desired_signals
            state.controller_status = ControllerStatus.ONLINE
            state.pending_command_id = None

            if state.mode == TrafficMode.DEGRADED and state.actual_signals.is_all_red():
                state.mode = TrafficMode.AUTOMATIC
                audit_records.append(
                    AuditEventRecord(
                        event_type="FAIL_SAFE_RECOVERED",
                        description=(
                            f"Controller ACKed ALL_RED command '{command_id}'; recovered from DEGRADED to AUTOMATIC."
                        ),
                        previous_state=previous_snapshot,
                        new_state=state.snapshot_summary(),
                    )
                )
            else:
                audit_records.append(
                    AuditEventRecord(
                        event_type="CONTROLLER_ACK",
                        description=f"Controller ACKed command '{command_id}'. Actual signals updated.",
                        previous_state=previous_snapshot,
                        new_state=state.snapshot_summary(),
                    )
                )
            return EngineResult(state=state, audit_records=audit_records)

        # NACK or OFFLINE -> enter DEGRADED / FAIL_SAFE without mutating actual_signals to GREEN
        state.mode = TrafficMode.DEGRADED
        state.controller_status = (
            ControllerStatus.OFFLINE if status == ControllerAckStatus.OFFLINE else ControllerStatus.DEGRADED
        )
        state.pending_command_id = None
        state.target_phase = None
        state.active_phase = None
        state.transition_phase = TransitionPhase.IDLE_ALL_RED
        state.transition_deadline = None
        state.manual_override_phase = None
        state.manual_override_expires_at = None
        state.desired_signals = SignalState.all_red()

        audit_records.append(
            AuditEventRecord(
                event_type=f"CONTROLLER_{status.value}",
                description=(
                    f"Controller reported {status.value} for command '{command_id}' ({reason or 'no reason'}). "
                    "Entered DEGRADED / FAIL_SAFE mode."
                ),
                previous_state=previous_snapshot,
                new_state=state.snapshot_summary(),
            )
        )
        return EngineResult(state=state, audit_records=audit_records)

    def handle_controller_timeout(self, state: JunctionDomainState, command_id: str) -> EngineResult:
        if state.pending_command_id != command_id:
            return EngineResult(state=state)
        prev = state.snapshot_summary()
        state.mode = TrafficMode.DEGRADED
        state.controller_status = ControllerStatus.DEGRADED
        state.pending_command_id = None
        state.target_phase = None
        state.active_phase = None
        state.transition_phase = TransitionPhase.IDLE_ALL_RED
        state.transition_deadline = None
        state.desired_signals = SignalState.all_red()
        return EngineResult(
            state=state,
            audit_records=[
                AuditEventRecord(
                    event_type="CONTROLLER_TIMEOUT",
                    description=(
                        f"Controller command '{command_id}' timed out awaiting ACK. "
                        "Entered DEGRADED / FAIL_SAFE mode."
                    ),
                    previous_state=prev,
                    new_state=state.snapshot_summary(),
                )
            ],
        )

    def _begin_yellow_clearance(
        self,
        state: JunctionDomainState,
        target_phase: PhaseGroup,
        now: datetime,
        audit_records: list[AuditEventRecord],
    ) -> EngineResult:
        if state.active_phase is None:
            return self._activate_green(state, target_phase, now, audit_records)
        prev = state.snapshot_summary()
        yellow_signals = SignalState.for_phase(state.active_phase, SignalColor.YELLOW)
        self.validator.validate_transition(
            state.desired_signals,
            state.transition_phase,
            yellow_signals,
            TransitionPhase.YELLOW,
        )
        state.desired_signals = yellow_signals
        state.transition_phase = TransitionPhase.YELLOW
        state.target_phase = target_phase
        state.transition_started_at = now
        state.transition_deadline = now + timedelta(seconds=self.yellow_seconds)
        audit_records.append(
            AuditEventRecord(
                event_type="TRANSITION_YELLOW",
                description=(
                    f"Started mandatory {self.yellow_seconds}s YELLOW clearance on {state.active_phase.value} "
                    f"before switching to {target_phase.value}."
                ),
                previous_state=prev,
                new_state=state.snapshot_summary(),
            )
        )
        return EngineResult(
            state=state,
            emitted_command_signals=yellow_signals,
            emitted_command_reason=f"YELLOW_CLEARANCE_FOR_{target_phase.value}",
            schedule_deadline=state.transition_deadline,
            audit_records=audit_records,
        )

    def _activate_green(
        self,
        state: JunctionDomainState,
        target_phase: PhaseGroup,
        now: datetime,
        audit_records: list[AuditEventRecord],
    ) -> EngineResult:
        prev = state.snapshot_summary()
        green_signals = SignalState.for_phase(target_phase, SignalColor.GREEN)
        self.validator.validate_transition(
            state.desired_signals,
            state.transition_phase,
            green_signals,
            TransitionPhase.GREEN,
        )
        state.desired_signals = green_signals
        state.transition_phase = TransitionPhase.GREEN
        state.active_phase = target_phase
        state.target_phase = None
        state.transition_started_at = now
        state.transition_deadline = None
        audit_records.append(
            AuditEventRecord(
                event_type="TRANSITION_GREEN",
                description=f"Activated desired GREEN for {target_phase.value} ({state.mode.value} mode).",
                previous_state=prev,
                new_state=state.snapshot_summary(),
            )
        )
        return EngineResult(
            state=state,
            emitted_command_signals=green_signals,
            emitted_command_reason=f"ACTIVATE_GREEN_{target_phase.value}",
            audit_records=audit_records,
        )
