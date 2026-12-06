from __future__ import annotations

from typing import Any

from .enums import Direction, PhaseGroup, SignalColor, TransitionPhase
from .exceptions import (
    ConflictingGreensError,
    DirectStateWriteError,
    InvalidTransitionError,
)
from .models import SignalState


class SafetyValidator:
    """Enforces non-negotiable factory traffic signal safety invariants."""

    RAW_SIGNAL_KEYS = {"north", "south", "east", "west", "signals", "desired_signals", "actual_signals"}

    @staticmethod
    def validate_signals(signals: SignalState) -> None:
        ns_active = signals.NORTH in (SignalColor.GREEN, SignalColor.YELLOW) or signals.SOUTH in (
            SignalColor.GREEN,
            SignalColor.YELLOW,
        )
        ew_active = signals.EAST in (SignalColor.GREEN, SignalColor.YELLOW) or signals.WEST in (
            SignalColor.GREEN,
            SignalColor.YELLOW,
        )
        if ns_active and ew_active:
            raise ConflictingGreensError(
                "Safety violation: NORTH+SOUTH and EAST+WEST cannot be GREEN or YELLOW simultaneously."
            )

    @classmethod
    def is_safe(cls, signals: SignalState) -> bool:
        try:
            cls.validate_signals(signals)
            return True
        except ConflictingGreensError:
            return False

    @staticmethod
    def active_axis(signals: SignalState) -> PhaseGroup | None:
        ns_active = signals.NORTH != SignalColor.RED or signals.SOUTH != SignalColor.RED
        ew_active = signals.EAST != SignalColor.RED or signals.WEST != SignalColor.RED
        if ns_active and ew_active:
            raise ConflictingGreensError("Both axes are non-RED simultaneously.")
        if ns_active:
            return PhaseGroup.NORTH_SOUTH
        if ew_active:
            return PhaseGroup.EAST_WEST
        return None

    @classmethod
    def validate_transition(
        cls,
        current_signals: SignalState,
        current_phase: TransitionPhase,
        next_signals: SignalState,
        next_phase: TransitionPhase,
    ) -> None:
        cls.validate_signals(current_signals)
        cls.validate_signals(next_signals)

        current_axis = cls.active_axis(current_signals)
        next_axis = cls.active_axis(next_signals)

        # Fail-safe / ALL_RED is always permitted from any phase for emergency stop / degraded mode
        if next_phase in (TransitionPhase.ALL_RED, TransitionPhase.IDLE_ALL_RED) and next_signals.is_all_red():
            return

        if current_phase == TransitionPhase.GREEN:
            if next_phase == TransitionPhase.GREEN:
                if current_axis != next_axis:
                    raise InvalidTransitionError(
                        "Safety violation: Direct GREEN -> GREEN phase switch is forbidden. "
                        "Mandatory YELLOW (5s) -> ALL_RED (2s) clearance sequence required."
                    )
                return
            if next_phase == TransitionPhase.YELLOW:
                if current_axis != next_axis:
                    raise InvalidTransitionError(
                        "Safety violation: YELLOW clearance must occur on the currently active GREEN axis."
                    )
                return
            raise InvalidTransitionError(
                f"Invalid transition from GREEN to {next_phase.value}."
            )

        if current_phase == TransitionPhase.YELLOW:
            if next_phase == TransitionPhase.GREEN:
                raise InvalidTransitionError(
                    "Safety violation: Cannot jump from YELLOW directly to GREEN; ALL_RED clearance required."
                )
            if next_phase == TransitionPhase.YELLOW and current_axis == next_axis:
                return
            raise InvalidTransitionError(
                f"Invalid transition from YELLOW to {next_phase.value}."
            )

        if current_phase in (TransitionPhase.ALL_RED, TransitionPhase.IDLE_ALL_RED):
            if next_phase == TransitionPhase.GREEN and next_axis is not None:
                return
            if next_phase in (TransitionPhase.ALL_RED, TransitionPhase.IDLE_ALL_RED):
                return
            raise InvalidTransitionError(
                f"Invalid transition from {current_phase.value} to {next_phase.value}."
            )

    @classmethod
    def reject_raw_state_write(cls, payload: dict[str, Any]) -> None:
        lowered = {str(k).lower() for k in payload.keys()}
        forbidden = lowered.intersection(cls.RAW_SIGNAL_KEYS)
        if forbidden:
            raise DirectStateWriteError(
                f"Direct signal state writes are forbidden ({', '.join(sorted(forbidden))}). "
                "Submit an operator intent/command instead."
            )
