from datetime import datetime, timedelta, timezone

import pytest

from apps.traffic_engine.domain import (
    ArbitrationRejectedError,
    CommandIntent,
    ConflictingGreensError,
    ControllerAckStatus,
    ControllerStatus,
    DirectStateWriteError,
    Direction,
    EventType,
    InvalidTransitionError,
    JunctionDomainState,
    PhaseGroup,
    QueueUnderflowError,
    QueuedVehicle,
    SafetyValidator,
    SignalColor,
    SignalState,
    StaleSequenceError,
    TrafficMode,
    TrafficScheduler,
    TrafficStateMachine,
    TransitionPhase,
    VehicleType,
    score_direction,
)


def _now() -> datetime:
    return datetime(2026, 12, 6, 10, 0, 0, tzinfo=timezone.utc)


def test_safety_validator_allows_non_conflicting_greens():
    ns_green = SignalState.for_phase(PhaseGroup.NORTH_SOUTH, SignalColor.GREEN)
    ew_green = SignalState.for_phase(PhaseGroup.EAST_WEST, SignalColor.GREEN)
    assert SafetyValidator.is_safe(ns_green) is True
    assert SafetyValidator.is_safe(ew_green) is True
    assert SafetyValidator.is_safe(SignalState.all_red()) is True


def test_safety_validator_rejects_conflicting_greens():
    bad = SignalState(
        NORTH=SignalColor.GREEN,
        SOUTH=SignalColor.GREEN,
        EAST=SignalColor.GREEN,
        WEST=SignalColor.RED,
    )
    assert SafetyValidator.is_safe(bad) is False
    with pytest.raises(ConflictingGreensError):
        SafetyValidator.validate_signals(bad)


def test_safety_validator_forbids_direct_green_to_green_and_yellow_to_green():
    ns_green = SignalState.for_phase(PhaseGroup.NORTH_SOUTH, SignalColor.GREEN)
    ew_green = SignalState.for_phase(PhaseGroup.EAST_WEST, SignalColor.GREEN)
    ns_yellow = SignalState.for_phase(PhaseGroup.NORTH_SOUTH, SignalColor.YELLOW)

    with pytest.raises(InvalidTransitionError):
        SafetyValidator.validate_transition(
            ns_green, TransitionPhase.GREEN, ew_green, TransitionPhase.GREEN
        )

    with pytest.raises(InvalidTransitionError):
        SafetyValidator.validate_transition(
            ns_yellow, TransitionPhase.YELLOW, ew_green, TransitionPhase.GREEN
        )


def test_safety_validator_rejects_raw_state_writes():
    with pytest.raises(DirectStateWriteError):
        SafetyValidator.reject_raw_state_write({"north": "GREEN", "south": "GREEN"})


def test_scoring_formula_and_starvation_protection():
    now = _now()
    north_q = [
        QueuedVehicle(f"t-{i}", VehicleType.TRUCK, Direction.NORTH, now - timedelta(seconds=20), i + 1)
        for i in range(5)
    ]
    west_q = [
        QueuedVehicle(f"e-{i}", VehicleType.EMPLOYEE_VEHICLE, Direction.WEST, now - timedelta(seconds=80), i + 1)
        for i in range(7)
    ]

    north_score = score_direction(Direction.NORTH, north_q, now)
    west_score = score_direction(Direction.WEST, west_q, now)

    # NORTH: (5*10) + (3*20) + (20*0.5) + 0 = 120
    assert north_score.score == 120.0
    # WEST: (7*10) + (1*20) + (80*0.5) + 50 (starvation) = 180
    assert west_score.score == 180.0


def test_mandatory_clearance_sequence_yellow_5s_then_all_red_2s_then_green():
    now = _now()
    machine = TrafficStateMachine()
    state = JunctionDomainState(junction_id="junction-a")

    # 1. Truck arrives on NORTH -> immediately activates GREEN for NORTH_SOUTH
    res1 = machine.ingest_telemetry(
        state,
        event_id="evt-1",
        vehicle_id="truck-1",
        vehicle_type=VehicleType.TRUCK,
        direction=Direction.NORTH,
        event_type=EventType.VEHICLE_ARRIVED,
        sequence_no=1,
        timestamp=now,
        now=now,
    )
    assert res1.state.transition_phase == TransitionPhase.GREEN
    assert res1.state.active_phase == PhaseGroup.NORTH_SOUTH
    assert res1.state.desired_signals == SignalState.for_phase(PhaseGroup.NORTH_SOUTH, SignalColor.GREEN)

    # 2. Emergency arrives on EAST -> must enter YELLOW (5s) first, NOT direct GREEN!
    t1 = now + timedelta(seconds=1)
    res2 = machine.ingest_telemetry(
        state,
        event_id="evt-2",
        vehicle_id="amb-1",
        vehicle_type=VehicleType.EMERGENCY,
        direction=Direction.EAST,
        event_type=EventType.VEHICLE_ARRIVED,
        sequence_no=1,
        timestamp=t1,
        now=t1,
    )
    assert res2.state.mode == TrafficMode.EMERGENCY
    assert res2.state.transition_phase == TransitionPhase.YELLOW
    assert res2.state.target_phase == PhaseGroup.EAST_WEST
    assert res2.state.transition_deadline == t1 + timedelta(seconds=5)
    assert res2.state.desired_signals == SignalState.for_phase(PhaseGroup.NORTH_SOUTH, SignalColor.YELLOW)

    # 3. After 5s -> enters ALL_RED (2s)
    t2 = t1 + timedelta(seconds=5)
    res3 = machine.advance_timer(state, t2)
    assert res3.state.transition_phase == TransitionPhase.ALL_RED
    assert res3.state.transition_deadline == t2 + timedelta(seconds=2)
    assert res3.state.desired_signals == SignalState.all_red()

    # 4. After 2s -> enters GREEN for EAST_WEST
    t3 = t2 + timedelta(seconds=2)
    res4 = machine.advance_timer(state, t3)
    assert res4.state.transition_phase == TransitionPhase.GREEN
    assert res4.state.active_phase == PhaseGroup.EAST_WEST
    assert res4.state.desired_signals == SignalState.for_phase(PhaseGroup.EAST_WEST, SignalColor.GREEN)


def test_out_of_order_sequence_and_queue_never_below_zero():
    now = _now()
    machine = TrafficStateMachine()
    state = JunctionDomainState(junction_id="junction-a")

    with pytest.raises(QueueUnderflowError):
        machine.ingest_telemetry(
            state,
            event_id="evt-underflow",
            vehicle_id="truck-0",
            vehicle_type=VehicleType.TRUCK,
            direction=Direction.NORTH,
            event_type=EventType.VEHICLE_CLEARED,
            sequence_no=1,
            timestamp=now,
            now=now,
        )
    assert len(state.queues[Direction.NORTH]) == 0

    machine.ingest_telemetry(
        state,
        event_id="evt-seq-3",
        vehicle_id="truck-1",
        vehicle_type=VehicleType.TRUCK,
        direction=Direction.NORTH,
        event_type=EventType.VEHICLE_ARRIVED,
        sequence_no=3,
        timestamp=now,
        now=now,
    )
    with pytest.raises(StaleSequenceError):
        machine.ingest_telemetry(
            state,
            event_id="evt-seq-2",
            vehicle_id="truck-1",
            vehicle_type=VehicleType.TRUCK,
            direction=Direction.NORTH,
            event_type=EventType.VEHICLE_CLEARED,
            sequence_no=2,
            timestamp=now,
            now=now,
        )
    assert len(state.queues[Direction.NORTH]) == 1


def test_manual_override_arbitration_and_emergency_preemption():
    now = _now()
    machine = TrafficStateMachine()
    state = JunctionDomainState(junction_id="junction-a")

    # Manual GREEN on NORTH
    res = machine.handle_command(state, CommandIntent.MANUAL_GREEN_REQUEST, Direction.NORTH, now)
    assert res.state.mode == TrafficMode.MANUAL
    assert res.state.active_phase == PhaseGroup.NORTH_SOUTH

    # Conflicting manual request on EAST rejected
    with pytest.raises(ArbitrationRejectedError):
        machine.handle_command(state, CommandIntent.MANUAL_GREEN_REQUEST, Direction.EAST, now + timedelta(seconds=1))

    # Emergency on EAST preempts MANUAL mode!
    t_emg = now + timedelta(seconds=2)
    res_emg = machine.ingest_telemetry(
        state,
        event_id="evt-emg",
        vehicle_id="fire-1",
        vehicle_type=VehicleType.EMERGENCY,
        direction=Direction.EAST,
        event_type=EventType.VEHICLE_ARRIVED,
        sequence_no=1,
        timestamp=t_emg,
        now=t_emg,
    )
    assert res_emg.state.mode == TrafficMode.EMERGENCY
    assert res_emg.state.transition_phase == TransitionPhase.YELLOW

    # Manual request during emergency rejected
    with pytest.raises(ArbitrationRejectedError):
        machine.handle_command(state, CommandIntent.MANUAL_GREEN_REQUEST, Direction.NORTH, t_emg + timedelta(seconds=1))


def test_manual_override_expires_automatically():
    now = _now()
    machine = TrafficStateMachine(manual_override_seconds=300)
    state = JunctionDomainState(junction_id="junction-a")

    machine.handle_command(state, CommandIntent.MANUAL_GREEN_REQUEST, Direction.NORTH, now)
    assert state.mode == TrafficMode.MANUAL

    later = now + timedelta(seconds=301)
    machine.evaluate_and_step(state, later)
    assert state.mode == TrafficMode.AUTOMATIC
    assert state.manual_override_phase is None


def test_desired_vs_actual_nack_and_stale_ack_protection():
    now = _now()
    machine = TrafficStateMachine()
    state = JunctionDomainState(junction_id="junction-a")

    machine.ingest_telemetry(
        state,
        event_id="evt-1",
        vehicle_id="truck-1",
        vehicle_type=VehicleType.TRUCK,
        direction=Direction.NORTH,
        event_type=EventType.VEHICLE_ARRIVED,
        sequence_no=1,
        timestamp=now,
        now=now,
    )
    state.pending_command_id = "cmd-2"
    state.controller_status = ControllerStatus.PENDING

    # Stale command ACK must NOT mutate actual_signals
    machine.handle_controller_ack(
        state,
        command_id="cmd-1",
        command_desired_signals=SignalState.for_phase(PhaseGroup.NORTH_SOUTH, SignalColor.GREEN),
        status=ControllerAckStatus.ACK,
    )
    assert state.actual_signals == SignalState.all_red()

    # NACK on active command forces DEGRADED / FAIL_SAFE and keeps actual_signals RED
    machine.handle_controller_ack(
        state,
        command_id="cmd-2",
        command_desired_signals=SignalState.for_phase(PhaseGroup.NORTH_SOUTH, SignalColor.GREEN),
        status=ControllerAckStatus.NACK,
        reason="Relay fault",
    )
    assert state.mode == TrafficMode.DEGRADED
    assert state.controller_status == ControllerStatus.DEGRADED
    assert state.desired_signals == SignalState.all_red()
    assert state.actual_signals == SignalState.all_red()


def test_all_red_refuses_green_if_actual_signals_not_confirmed_all_red():
    now = _now()
    machine = TrafficStateMachine()
    state = JunctionDomainState(
        junction_id="junction-a",
        mode=TrafficMode.AUTOMATIC,
        transition_phase=TransitionPhase.ALL_RED,
        target_phase=PhaseGroup.EAST_WEST,
        desired_signals=SignalState.all_red(),
        # Physical PLC still shows NORTH/SOUTH GREEN (un-ACKed clearance!)
        actual_signals=SignalState.for_phase(PhaseGroup.NORTH_SOUTH, SignalColor.GREEN),
        pending_command_id="cmd-allred-pending",
        transition_deadline=now,
    )
    res = machine.advance_timer(state, now + timedelta(seconds=2))
    assert res.state.mode == TrafficMode.DEGRADED
    assert res.state.desired_signals == SignalState.all_red()
