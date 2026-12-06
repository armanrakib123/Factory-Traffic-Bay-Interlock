from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from django.conf import settings
from django.db import IntegrityError, transaction

from apps.audit.services import AuditService
from apps.controllers.adapters import DispatchAction, SimulatedPlcController
from apps.controllers.models import ControllerCommand
from apps.junctions.concurrency import junction_lock_manager
from apps.junctions.models import Junction, JunctionState, VehicleSequenceTracker
from apps.junctions.persistence_mapper import PersistenceMapper
from apps.telemetry.models import ProcessedEvent
from apps.traffic_engine.domain import (
    CommandIntent,
    ControllerAckStatus,
    ControllerStatus,
    Direction,
    EngineResult,
    EventType,
    QueueUnderflowError,
    SafetyValidator,
    SignalState,
    StaleSequenceError,
    TrafficMode,
    TrafficScheduler,
    TrafficStateMachine,
    TransitionPhase,
    VehicleType,
)
from apps.traffic_engine.services.timer_scheduler import (
    NonBlockingTransitionScheduler,
    transition_scheduler,
)


@dataclass
class TelemetryOutcome:
    status: str
    message: str
    event_id: str
    junction_id: str
    command_id: str | None = None


class JunctionOrchestrator:
    """
    Coordinates per-junction locking, DB transactions, the pure Python Domain Engine,
    PLC Controller Adapter dispatch, audit logging, and non-blocking timers.
    """

    def __init__(
        self,
        plc_adapter: SimulatedPlcController | None = None,
        scheduler_service: NonBlockingTransitionScheduler | None = None,
    ) -> None:
        self.plc_adapter = plc_adapter or SimulatedPlcController()
        self.timer_scheduler = scheduler_service or transition_scheduler

    def _build_state_machine(self) -> TrafficStateMachine:
        return TrafficStateMachine(
            validator=SafetyValidator(),
            scheduler=TrafficScheduler(),
            yellow_seconds=getattr(settings, "YELLOW_DURATION_SECONDS", 5),
            all_red_seconds=getattr(settings, "ALL_RED_DURATION_SECONDS", 2),
            manual_override_seconds=getattr(settings, "MANUAL_OVERRIDE_TIMEOUT_SECONDS", 300),
        )

    def ensure_default_junction(self) -> Junction:
        junction, created = Junction.objects.get_or_create(
            id="junction-a",
            defaults={
                "name": "Junction A",
                "location": "Main Assembly Corridor",
                "enabled": True,
            },
        )
        JunctionState.objects.get_or_create(junction=junction)
        if created:
            from apps.audit.models import AuditLog

            AuditLog.objects.create(
                junction=junction,
                event_type="JUNCTION_CREATED",
                mode="AUTOMATIC",
                description="Initialized default Junction A (Main Assembly Corridor).",
                previous_state={},
                new_state={"mode": "AUTOMATIC", "transition_phase": "IDLE_ALL_RED"},
            )
        return junction

    def create_junction(
        self,
        junction_id: str | None,
        name: str,
        location: str = "",
        enabled: bool = True,
    ) -> Junction:
        from django.utils.text import slugify

        resolved_id = (junction_id or slugify(name) or "junction").strip().lower()
        with transaction.atomic():
            junction = Junction.objects.create(
                id=resolved_id,
                name=name,
                location=location,
                enabled=enabled,
            )
            JunctionState.objects.create(junction=junction)
            from apps.audit.models import AuditLog

            AuditLog.objects.create(
                junction=junction,
                event_type="JUNCTION_CREATED",
                mode="AUTOMATIC",
                description=f"Created junction '{name}' ({resolved_id}) at '{location}'.",
                previous_state={},
                new_state={"mode": "AUTOMATIC", "transition_phase": "IDLE_ALL_RED"},
            )
            return junction

    def ingest_telemetry(
        self,
        event_id: str,
        vehicle_id: str,
        vehicle_type: str,
        direction: str,
        event_type: str,
        sequence_no: int,
        event_timestamp: datetime,
        junction_id: str | None = None,
        enable_timers: bool = True,
    ) -> TelemetryOutcome:
        target_junction_id = junction_id or self._resolve_default_junction_id()
        now = datetime.now(timezone.utc)
        machine = self._build_state_machine()

        dispatch_action: DispatchAction | None = None
        schedule_deadline: datetime | None = None

        with junction_lock_manager.acquire(target_junction_id):
            with transaction.atomic():
                # 1. Idempotency check (also protected by PK UNIQUE constraint on ProcessedEvent.event_id)
                if ProcessedEvent.objects.filter(event_id=event_id).exists():
                    return TelemetryOutcome(
                        status="DUPLICATE_IGNORED",
                        message=f"Duplicate event_id '{event_id}' ignored safely.",
                        event_id=event_id,
                        junction_id=target_junction_id,
                    )

                junction, state_model, domain_state = PersistenceMapper.load_locked(target_junction_id)

                try:
                    result = machine.ingest_telemetry(
                        state=domain_state,
                        event_id=event_id,
                        vehicle_id=vehicle_id,
                        vehicle_type=VehicleType(vehicle_type),
                        direction=Direction(direction),
                        event_type=EventType(event_type),
                        sequence_no=sequence_no,
                        timestamp=event_timestamp,
                        now=now,
                    )
                except StaleSequenceError as exc:
                    ProcessedEvent.objects.create(
                        event_id=event_id,
                        junction=junction,
                        vehicle_id=vehicle_id,
                        vehicle_type=vehicle_type,
                        direction=direction,
                        event_type=event_type,
                        sequence_no=sequence_no,
                        event_timestamp=event_timestamp,
                        processing_status="STALE_SEQUENCE_IGNORED",
                    )
                    AuditService.record_all(
                        junction,
                        domain_state.mode,
                        [
                            self._simple_audit(
                                "STALE_SEQUENCE_IGNORED",
                                str(exc),
                                Direction(direction),
                                domain_state.snapshot_summary(),
                            )
                        ],
                    )
                    return TelemetryOutcome(
                        status="STALE_SEQUENCE_IGNORED",
                        message=str(exc),
                        event_id=event_id,
                        junction_id=target_junction_id,
                    )
                except QueueUnderflowError as exc:
                    ProcessedEvent.objects.create(
                        event_id=event_id,
                        junction=junction,
                        vehicle_id=vehicle_id,
                        vehicle_type=vehicle_type,
                        direction=direction,
                        event_type=event_type,
                        sequence_no=sequence_no,
                        event_timestamp=event_timestamp,
                        processing_status="REJECTED_UNDERFLOW",
                    )
                    AuditService.record_all(
                        junction,
                        domain_state.mode,
                        [
                            self._simple_audit(
                                "QUEUE_UNDERFLOW_REJECTED",
                                str(exc),
                                Direction(direction),
                                domain_state.snapshot_summary(),
                            )
                        ],
                    )
                    raise

                try:
                    ProcessedEvent.objects.create(
                        event_id=event_id,
                        junction=junction,
                        vehicle_id=vehicle_id,
                        vehicle_type=vehicle_type,
                        direction=direction,
                        event_type=event_type,
                        sequence_no=sequence_no,
                        event_timestamp=event_timestamp,
                        processing_status="PROCESSED",
                    )
                except IntegrityError:
                    return TelemetryOutcome(
                        status="DUPLICATE_IGNORED",
                        message=f"Duplicate event_id '{event_id}' caught by unique constraint.",
                        event_id=event_id,
                        junction_id=target_junction_id,
                    )

                dispatch_action, schedule_deadline = self._persist_and_prepare_effects(
                    junction, state_model, result
                )

            if enable_timers:
                self._schedule_side_effects(
                    target_junction_id,
                    dispatch_action,
                    schedule_deadline,
                    domain_state=result.state,
                )

        return TelemetryOutcome(
            status="PROCESSED",
            message=f"Processed {event_type} for {vehicle_type} '{vehicle_id}' on {direction}.",
            event_id=event_id,
            junction_id=target_junction_id,
            command_id=dispatch_action.command.command_id if dispatch_action else None,
        )

    def handle_operator_command(
        self,
        junction_id: str,
        payload: dict[str, Any],
        enable_timers: bool = True,
    ) -> dict[str, Any]:
        # Hard Safety Invariant 3: Reject direct signal state writes
        SafetyValidator.reject_raw_state_write(payload)

        intent = CommandIntent(payload["command"])
        direction_raw = payload.get("direction")
        direction = Direction(direction_raw) if direction_raw else None
        now = datetime.now(timezone.utc)
        machine = self._build_state_machine()

        dispatch_action: DispatchAction | None = None
        schedule_deadline: datetime | None = None

        with junction_lock_manager.acquire(junction_id):
            with transaction.atomic():
                junction, state_model, domain_state = PersistenceMapper.load_locked(junction_id)
                result = machine.handle_command(
                    state=domain_state,
                    intent=intent,
                    direction=direction,
                    now=now,
                )
                dispatch_action, schedule_deadline = self._persist_and_prepare_effects(
                    junction, state_model, result
                )

            if enable_timers:
                self._schedule_side_effects(
                    junction_id,
                    dispatch_action,
                    schedule_deadline,
                    domain_state=result.state,
                )

        return {
            "status": "ACCEPTED",
            "command": intent.value,
            "junction_id": junction_id,
            "command_id": dispatch_action.command.command_id if dispatch_action else None,
            "mode": result.state.mode.value,
            "transition_phase": result.state.transition_phase.value,
        }

    def process_controller_ack(
        self,
        junction_id: str,
        command_id: str | None,
        status: str,
        reason: str = "",
        delay_ms: int = 0,
        enable_timers: bool = True,
    ) -> dict[str, Any]:
        ack_status = ControllerAckStatus(status)

        if delay_ms > 0 and enable_timers:
            def _delayed() -> None:
                self.process_controller_ack(
                    junction_id=junction_id,
                    command_id=command_id,
                    status=ack_status.value,
                    reason=reason or f"Delayed {status} ({delay_ms}ms)",
                    delay_ms=0,
                    enable_timers=enable_timers,
                )

            async_key = command_id or f"delayed-{junction_id}-{datetime.now(timezone.utc).timestamp()}"
            self.timer_scheduler.schedule_ack(async_key, delay_ms, _delayed)
            return {
                "status": "SCHEDULED_DELAYED_ACK",
                "junction_id": junction_id,
                "command_id": command_id,
                "delay_ms": delay_ms,
                "target_status": ack_status.value,
            }

        now = datetime.now(timezone.utc)
        machine = self._build_state_machine()
        dispatch_action: DispatchAction | None = None
        schedule_deadline: datetime | None = None

        with junction_lock_manager.acquire(junction_id):
            with transaction.atomic():
                junction, state_model, domain_state = PersistenceMapper.load_locked(junction_id)

                # If OFFLINE heartbeat sent without a specific command_id, force DEGRADED/OFFLINE
                if command_id is None and ack_status == ControllerAckStatus.OFFLINE:
                    resolved_cmd_id = domain_state.pending_command_id or "heartbeat-offline"
                    domain_state.pending_command_id = resolved_cmd_id
                    result = machine.handle_controller_ack(
                        state=domain_state,
                        command_id=resolved_cmd_id,
                        command_desired_signals=SignalState.all_red(),
                        status=ControllerAckStatus.OFFLINE,
                        reason=reason or "Controller went OFFLINE",
                    )
                    dispatch_action, schedule_deadline = self._persist_and_prepare_effects(
                        junction, state_model, result, sync_queues=False
                    )
                else:
                    resolved_cmd_id = command_id or domain_state.pending_command_id
                    if not resolved_cmd_id:
                        return {
                            "status": "NO_PENDING_COMMAND",
                            "junction_id": junction_id,
                            "mode": domain_state.mode.value,
                            "controller_status": domain_state.controller_status.value,
                        }

                    cmd = ControllerCommand.objects.filter(
                        command_id=resolved_cmd_id,
                        junction=junction,
                    ).first()
                    if cmd is None:
                        result = machine.handle_controller_ack(
                            state=domain_state,
                            command_id=resolved_cmd_id,
                            command_desired_signals=SignalState.all_red(),
                            status=ack_status,
                            reason=reason,
                        )
                    else:
                        if cmd.status == "PENDING":
                            cmd.status = ack_status.value
                            cmd.response_reason = reason
                            cmd.acknowledged_at = now
                            cmd.save()
                        cmd_signals = SignalState.from_dict(cmd.desired_signals)
                        result = machine.handle_controller_ack(
                            state=domain_state,
                            command_id=resolved_cmd_id,
                            command_desired_signals=cmd_signals,
                            status=ack_status,
                            reason=reason,
                        )

                    # If we just recovered from DEGRADED to AUTOMATIC, re-evaluate queued vehicles
                    if (
                        ack_status == ControllerAckStatus.ACK
                        and result.state.mode == TrafficMode.AUTOMATIC
                        and result.state.pending_command_id is None
                        and result.state.transition_phase == TransitionPhase.IDLE_ALL_RED
                    ):
                        step_res = machine.evaluate_and_step(result.state, now)
                        step_res.audit_records = result.audit_records + step_res.audit_records
                        result = step_res
                    elif (
                        ack_status == ControllerAckStatus.ACK
                        and result.state.transition_phase == TransitionPhase.ALL_RED
                        and result.state.transition_deadline is not None
                        and now >= result.state.transition_deadline
                    ):
                        step_res = machine.advance_timer(result.state, now)
                        step_res.audit_records = result.audit_records + step_res.audit_records
                        result = step_res

                    dispatch_action, schedule_deadline = self._persist_and_prepare_effects(
                        junction, state_model, result, sync_queues=False
                    )

            self.timer_scheduler.cancel_ack_timeout(junction_id)
            if enable_timers:
                self._schedule_side_effects(
                    junction_id,
                    dispatch_action,
                    schedule_deadline,
                    domain_state=result.state,
                )

        return {
            "status": "PROCESSED",
            "junction_id": junction_id,
            "command_id": command_id,
            "ack_status": ack_status.value,
            "mode": result.state.mode.value,
            "controller_status": result.state.controller_status.value,
            "desired_signals": result.state.desired_signals.to_dict(),
            "actual_signals": result.state.actual_signals.to_dict(),
        }

    def process_controller_timeout(
        self,
        junction_id: str,
        command_id: str,
        enable_timers: bool = True,
    ) -> None:
        now = datetime.now(timezone.utc)
        machine = self._build_state_machine()
        with junction_lock_manager.acquire(junction_id):
            with transaction.atomic():
                junction, state_model, domain_state = PersistenceMapper.load_locked(junction_id)
                if domain_state.pending_command_id != command_id:
                    return
                ControllerCommand.objects.filter(
                    command_id=command_id,
                    status="PENDING",
                ).update(status="TIMEOUT", acknowledged_at=now, response_reason="ACK timeout")
                result = machine.handle_controller_timeout(domain_state, command_id)
                dispatch_action, schedule_deadline = self._persist_and_prepare_effects(
                    junction, state_model, result, sync_queues=False
                )
            if enable_timers:
                self._schedule_side_effects(
                    junction_id,
                    dispatch_action,
                    schedule_deadline,
                    domain_state=result.state,
                )

    def advance_transition_timer(
        self,
        junction_id: str,
        enable_timers: bool = True,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        machine = self._build_state_machine()
        dispatch_action: DispatchAction | None = None
        schedule_deadline: datetime | None = None

        with junction_lock_manager.acquire(junction_id):
            with transaction.atomic():
                junction, state_model, domain_state = PersistenceMapper.load_locked(junction_id)
                result = machine.advance_timer(domain_state, now)
                dispatch_action, schedule_deadline = self._persist_and_prepare_effects(
                    junction, state_model, result, sync_queues=False
                )

            if enable_timers:
                self._schedule_side_effects(
                    junction_id,
                    dispatch_action,
                    schedule_deadline,
                    domain_state=result.state,
                )

        return {
            "junction_id": junction_id,
            "mode": result.state.mode.value,
            "transition_phase": result.state.transition_phase.value,
            "desired_signals": result.state.desired_signals.to_dict(),
            "command_id": dispatch_action.command.command_id if dispatch_action else None,
        }

    def update_simulator_config(
        self,
        junction_id: str,
        plc_simulation_mode: str,
        plc_ack_delay_ms: int | None = None,
        enable_timers: bool = True,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        dispatch_action: DispatchAction | None = None
        schedule_deadline: datetime | None = None

        with junction_lock_manager.acquire(junction_id):
            with transaction.atomic():
                junction, state_model, domain_state = PersistenceMapper.load_locked(junction_id)
                prev_snapshot = domain_state.snapshot_summary()
                state_model.plc_simulation_mode = plc_simulation_mode
                if plc_ack_delay_ms is not None:
                    state_model.plc_ack_delay_ms = max(plc_ack_delay_ms, 20)

                if plc_simulation_mode == "OFFLINE":
                    domain_state.mode = TrafficMode.DEGRADED
                    domain_state.controller_status = ControllerStatus.OFFLINE
                    domain_state.desired_signals = SignalState.all_red()
                    domain_state.transition_phase = TransitionPhase.IDLE_ALL_RED
                    domain_state.transition_deadline = None
                    domain_state.active_phase = None
                    domain_state.target_phase = None
                    domain_state.pending_command_id = None
                    ControllerCommand.objects.filter(
                        junction=junction, status="PENDING"
                    ).update(status="OFFLINE", acknowledged_at=now)
                    PersistenceMapper.save(junction, state_model, domain_state, sync_queues=False)
                    AuditService.record_all(
                        junction,
                        domain_state.mode,
                        [
                            self._simple_audit(
                                "CONTROLLER_OFFLINE",
                                "Operator switched PLC simulator OFFLINE; entered DEGRADED / FAIL_SAFE.",
                                None,
                                domain_state.snapshot_summary(),
                                previous_state=prev_snapshot,
                            )
                        ],
                    )
                else:
                    if domain_state.controller_status == ControllerStatus.OFFLINE:
                        domain_state.controller_status = ControllerStatus.ONLINE
                    PersistenceMapper.save(junction, state_model, domain_state, sync_queues=False)
                    AuditService.record_all(
                        junction,
                        domain_state.mode,
                        [
                            self._simple_audit(
                                "PLC_SIMULATOR_CONFIGURED",
                                f"PLC simulation mode set to {plc_simulation_mode} (delay={state_model.plc_ack_delay_ms}ms).",
                                None,
                                domain_state.snapshot_summary(),
                                previous_state=prev_snapshot,
                            )
                        ],
                    )

                    # If transitioning from OFFLINE -> AUTO_ACK while DEGRADED, reconcile ALL_RED
                    if (
                        plc_simulation_mode == "AUTO_ACK"
                        and domain_state.mode == TrafficMode.DEGRADED
                    ):
                        machine = self._build_state_machine()
                        result = machine.handle_command(
                            domain_state,
                            CommandIntent.RESET_FAIL_SAFE,
                            None,
                            now,
                        )
                        dispatch_action, schedule_deadline = self._persist_and_prepare_effects(
                            junction, state_model, result, sync_queues=False
                        )

            if enable_timers and dispatch_action is not None:
                self._schedule_side_effects(junction_id, dispatch_action, schedule_deadline)

        return {
            "junction_id": junction_id,
            "plc_simulation_mode": state_model.plc_simulation_mode,
            "plc_ack_delay_ms": state_model.plc_ack_delay_ms,
            "controller_status": domain_state.controller_status.value,
            "mode": domain_state.mode.value,
        }

    def recover_incomplete_transitions(self) -> list[str]:
        """
        Crash Recovery Protocol executed on application startup:
        Detects any junction killed mid-transition (YELLOW / ALL_RED / pending ACK)
        and forces it safely into DEGRADED / FAIL_SAFE with an ALL_RED reconciliation command.
        """
        recovered: list[str] = []
        uncertain_ids = list(
            JunctionState.objects.filter(
                transition_phase__in=[TransitionPhase.YELLOW.value, TransitionPhase.ALL_RED.value]
            )
            .values_list("junction_id", flat=True)
        )
        pending_ids = list(
            JunctionState.objects.filter(pending_command_id__isnull=False)
            .values_list("junction_id", flat=True)
        )
        all_ids = sorted(set(uncertain_ids + pending_ids))

        for jid in all_ids:
            with junction_lock_manager.acquire(jid):
                with transaction.atomic():
                    junction, state_model, domain_state = PersistenceMapper.load_locked(jid)
                    prev = domain_state.snapshot_summary()
                    domain_state.mode = TrafficMode.DEGRADED
                    domain_state.controller_status = ControllerStatus.DEGRADED
                    domain_state.transition_phase = TransitionPhase.IDLE_ALL_RED
                    domain_state.active_phase = None
                    domain_state.target_phase = None
                    domain_state.transition_started_at = None
                    domain_state.transition_deadline = None
                    domain_state.desired_signals = SignalState.all_red()

                    ControllerCommand.objects.filter(
                        junction=junction,
                        status="PENDING",
                    ).update(status="SUPERSEDED", response_reason="Superseded by crash recovery")

                    import uuid

                    cmd_id = f"cmd-rec-{uuid.uuid4().hex[:10]}"
                    ControllerCommand.objects.create(
                        command_id=cmd_id,
                        junction=junction,
                        desired_signals=SignalState.all_red().to_dict(),
                        reason="CRASH_RECOVERY_ALL_RED_RECONCILIATION",
                        status="PENDING",
                    )
                    domain_state.pending_command_id = cmd_id
                    PersistenceMapper.save(junction, state_model, domain_state, sync_queues=False)
                    AuditService.record_all(
                        junction,
                        domain_state.mode,
                        [
                            self._simple_audit(
                                "CRASH_RECOVERY_DEGRADED",
                                (
                                    "Detected incomplete transition or pending command after restart. "
                                    f"Entered DEGRADED mode and issued ALL_RED reconciliation '{cmd_id}'."
                                ),
                                None,
                                domain_state.snapshot_summary(),
                                previous_state=prev,
                            )
                        ],
                    )
                    recovered.append(jid)
        return recovered

    def evaluate_starvation(self, junction_id: str, enable_timers: bool = True) -> None:
        now = datetime.now(timezone.utc)
        machine = self._build_state_machine()
        dispatch_action: DispatchAction | None = None
        schedule_deadline: datetime | None = None

        with junction_lock_manager.acquire(junction_id):
            with transaction.atomic():
                junction, state_model, domain_state = PersistenceMapper.load_locked(junction_id)
                result = machine.evaluate_and_step(domain_state, now)
                dispatch_action, schedule_deadline = self._persist_and_prepare_effects(
                    junction, state_model, result, sync_queues=False
                )
            if enable_timers:
                self._schedule_side_effects(
                    junction_id,
                    dispatch_action,
                    schedule_deadline,
                    domain_state=result.state,
                )

    def _persist_and_prepare_effects(
        self,
        junction: Junction,
        state_model: JunctionState,
        result: EngineResult,
        sync_queues: bool = True,
    ) -> tuple[DispatchAction | None, datetime | None]:
        dispatch_action: DispatchAction | None = None
        if result.emitted_command_signals is not None:
            dispatch_action = self.plc_adapter.dispatch(
                junction=junction,
                state_model=state_model,
                domain_state=result.state,
                desired_signals=result.emitted_command_signals,
                reason=result.emitted_command_reason or "SIGNAL_TRANSITION",
            )

        PersistenceMapper.save(junction, state_model, result.state, sync_queues=sync_queues)
        if result.audit_records:
            AuditService.record_all(junction, result.state.mode, result.audit_records)

        return dispatch_action, result.schedule_deadline

    def _schedule_side_effects(
        self,
        junction_id: str,
        dispatch_action: DispatchAction | None,
        schedule_deadline: datetime | None,
        domain_state=None,
    ) -> None:
        if dispatch_action is not None:
            cmd_id = dispatch_action.command.command_id
            if (
                dispatch_action.auto_response_status is not None
                and dispatch_action.auto_ack_delay_ms is not None
            ):
                status_val = dispatch_action.auto_response_status.value
                reason_val = dispatch_action.auto_response_reason

                def _auto_ack() -> None:
                    self.process_controller_ack(
                        junction_id=junction_id,
                        command_id=cmd_id,
                        status=status_val,
                        reason=reason_val,
                        delay_ms=0,
                        enable_timers=True,
                    )

                self.timer_scheduler.schedule_ack(
                    cmd_id,
                    dispatch_action.auto_ack_delay_ms,
                    _auto_ack,
                )
            elif dispatch_action.schedule_timeout:
                timeout_secs = getattr(settings, "CONTROLLER_ACK_TIMEOUT_SECONDS", 15)
                self.timer_scheduler.schedule_ack_timeout(
                    junction_id,
                    cmd_id,
                    timeout_secs,
                    lambda jid, cid: self.process_controller_timeout(jid, cid, enable_timers=True),
                )

        if schedule_deadline is not None:
            self.timer_scheduler.schedule_transition(
                junction_id,
                schedule_deadline,
                lambda jid: self.advance_transition_timer(jid, enable_timers=True),
            )
        elif (
            domain_state is not None
            and domain_state.mode == TrafficMode.AUTOMATIC
            and domain_state.transition_phase == TransitionPhase.GREEN
            and domain_state.active_phase is not None
        ):
            opposite = domain_state.active_phase.opposite
            if any(domain_state.queues[d] for d in opposite.directions):
                self.timer_scheduler.schedule_starvation_check(
                    junction_id,
                    5.0,
                    lambda jid: self.evaluate_starvation(jid, enable_timers=True),
                )

    def _resolve_default_junction_id(self) -> str:
        first = Junction.objects.filter(enabled=True).order_by("created_at", "id").first()
        if first:
            return first.id
        return self.ensure_default_junction().id

    @staticmethod
    def _simple_audit(
        event_type: str,
        description: str,
        direction: Direction | None,
        new_state: dict[str, Any],
        previous_state: dict[str, Any] | None = None,
    ):
        from apps.traffic_engine.domain import AuditEventRecord

        return AuditEventRecord(
            event_type=event_type,
            direction=direction,
            description=description,
            previous_state=previous_state or {},
            new_state=new_state,
        )


orchestrator = JunctionOrchestrator()
