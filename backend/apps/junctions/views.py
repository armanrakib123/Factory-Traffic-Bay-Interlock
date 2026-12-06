from datetime import datetime, timezone

from django.db import IntegrityError
from django.shortcuts import get_object_or_404
from django.utils.text import slugify
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.controllers.models import ControllerCommand
from apps.junctions.models import Junction, JunctionState, VehicleQueueItem
from apps.junctions.serializers import CreateJunctionSerializer, JunctionCommandSerializer
from apps.traffic_engine.domain import (
    ArbitrationRejectedError,
    DirectStateWriteError,
    Direction,
    JunctionDomainState,
    PhaseGroup,
    QueuedVehicle,
    SafetyValidator,
    SafetyViolationError,
    SignalState,
    TrafficMode,
    TrafficScheduler,
    TransitionPhase,
    VehicleType,
)
from apps.traffic_engine.services.orchestrator import orchestrator


def _build_junction_state_payload(junction: Junction) -> dict:
    state_model, _ = JunctionState.objects.get_or_create(junction=junction)
    queue_items = list(
        VehicleQueueItem.objects.filter(junction=junction).order_by("arrived_at", "id")
    )

    queues_by_dir: dict[str, list[dict]] = {d.value: [] for d in Direction}
    domain_queues: dict[Direction, list[QueuedVehicle]] = {d: [] for d in Direction}
    for item in queue_items:
        queues_by_dir[item.direction].append(
            {
                "vehicle_id": item.vehicle_id,
                "vehicle_type": item.vehicle_type,
                "direction": item.direction,
                "sequence_no": item.sequence_no,
                "arrived_at": item.arrived_at.isoformat(),
            }
        )
        domain_queues[Direction(item.direction)].append(
            QueuedVehicle(
                vehicle_id=item.vehicle_id,
                vehicle_type=VehicleType(item.vehicle_type),
                direction=Direction(item.direction),
                arrived_at=item.arrived_at,
                sequence_no=item.sequence_no,
            )
        )

    now = datetime.now(timezone.utc)
    scheduler = TrafficScheduler()
    domain_snapshot = JunctionDomainState(
        junction_id=junction.id,
        mode=TrafficMode(state_model.mode),
        active_phase=PhaseGroup(state_model.active_phase) if state_model.active_phase else None,
        queues=domain_queues,
    )
    scores = scheduler.get_phase_scores(domain_snapshot, now)

    recent_commands = list(
        ControllerCommand.objects.filter(junction=junction)
        .order_by("-created_at")[:10]
        .values(
            "command_id",
            "desired_signals",
            "reason",
            "status",
            "response_reason",
            "created_at",
            "acknowledged_at",
        )
    )

    remaining_seconds = None
    if state_model.transition_deadline:
        remaining_seconds = round(
            max((state_model.transition_deadline - now).total_seconds(), 0.0),
            1,
        )

    return {
        "id": junction.id,
        "name": junction.name,
        "location": junction.location,
        "enabled": junction.enabled,
        "mode": state_model.mode,
        "desired_signals": state_model.desired_signals,
        "actual_signals": state_model.actual_signals,
        "signals_diverged": state_model.desired_signals != state_model.actual_signals,
        "transition_phase": state_model.transition_phase,
        "active_phase": state_model.active_phase,
        "target_phase": state_model.target_phase,
        "transition_started_at": state_model.transition_started_at,
        "transition_deadline": state_model.transition_deadline,
        "transition_remaining_seconds": remaining_seconds,
        "controller_status": state_model.controller_status,
        "pending_command_id": state_model.pending_command_id,
        "plc_simulation_mode": state_model.plc_simulation_mode,
        "plc_ack_delay_ms": state_model.plc_ack_delay_ms,
        "manual_override_phase": state_model.manual_override_phase,
        "manual_override_expires_at": state_model.manual_override_expires_at,
        "version": state_model.version,
        "updated_at": state_model.updated_at,
        "queue_counts": {d: len(v) for d, v in queues_by_dir.items()},
        "total_queue": len(queue_items),
        "queues": queues_by_dir,
        "phase_scores": {
            phase.value: {
                "total_score": bd.total_score,
                "total_queue_size": bd.total_queue_size,
                "max_priority": bd.max_priority,
                "max_wait_seconds": bd.max_wait_seconds,
                "starvation_bonus": bd.starvation_bonus,
                "has_emergency": bd.has_emergency,
            }
            for phase, bd in scores.items()
        },
        "recent_commands": recent_commands,
    }


class JunctionListCreateView(APIView):
    @extend_schema(summary="List all configured factory junctions and their current states")
    def get(self, request: Request) -> Response:
        if not Junction.objects.exists():
            orchestrator.ensure_default_junction()
        junctions = Junction.objects.all().order_by("created_at", "id")
        data = [_build_junction_state_payload(j) for j in junctions]
        return Response({"junctions": data, "count": len(data)}, status=status.HTTP_200_OK)

    @extend_schema(
        request=CreateJunctionSerializer,
        summary="Create and configure a new factory junction dynamically",
    )
    def post(self, request: Request) -> Response:
        serializer = CreateJunctionSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"status": "INVALID_PAYLOAD", "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )
        data = serializer.validated_data
        resolved_id = (data.get("id") or slugify(data["name"]) or "junction").lower()
        try:
            junction = orchestrator.create_junction(
                junction_id=resolved_id,
                name=data["name"],
                location=data.get("location", ""),
                enabled=data.get("enabled", True),
            )
        except IntegrityError:
            return Response(
                {
                    "status": "ALREADY_EXISTS",
                    "error": f"Junction '{resolved_id}' already exists.",
                },
                status=status.HTTP_409_CONFLICT,
            )

        return Response(_build_junction_state_payload(junction), status=status.HTTP_201_CREATED)


class JunctionDetailView(APIView):
    @extend_schema(summary="Get full details and current state for a junction")
    def get(self, request: Request, junction_id: str) -> Response:
        junction = get_object_or_404(Junction, id=junction_id)
        return Response(_build_junction_state_payload(junction), status=status.HTTP_200_OK)


class JunctionStateView(APIView):
    @extend_schema(summary="Get live desired vs. actual signal state for a junction")
    def get(self, request: Request, junction_id: str) -> Response:
        junction = get_object_or_404(Junction, id=junction_id)
        return Response(_build_junction_state_payload(junction), status=status.HTTP_200_OK)


class JunctionQueuesView(APIView):
    @extend_schema(summary="Get direction-wise vehicle queues and scheduling scores")
    def get(self, request: Request, junction_id: str) -> Response:
        junction = get_object_or_404(Junction, id=junction_id)
        payload = _build_junction_state_payload(junction)
        return Response(
            {
                "junction_id": junction.id,
                "total_queue": payload["total_queue"],
                "queue_counts": payload["queue_counts"],
                "queues": payload["queues"],
                "phase_scores": payload["phase_scores"],
            },
            status=status.HTTP_200_OK,
        )


class JunctionCommandView(APIView):
    @extend_schema(
        request=JunctionCommandSerializer,
        summary="Submit an operator intent/command (never raw signal states)",
    )
    def post(self, request: Request, junction_id: str) -> Response:
        get_object_or_404(Junction, id=junction_id)

        # Explicitly reject direct raw signal state writes first (Safety Invariant 3)
        if isinstance(request.data, dict):
            try:
                SafetyValidator.reject_raw_state_write(request.data)
            except DirectStateWriteError as exc:
                return Response(
                    {"status": "DIRECT_STATE_WRITE_FORBIDDEN", "error": str(exc)},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        serializer = JunctionCommandSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"status": "INVALID_PAYLOAD", "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            outcome = orchestrator.handle_operator_command(
                junction_id=junction_id,
                payload=serializer.validated_data,
            )
        except DirectStateWriteError as exc:
            return Response(
                {"status": "DIRECT_STATE_WRITE_FORBIDDEN", "error": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except (ArbitrationRejectedError, SafetyViolationError) as exc:
            return Response(
                {"status": "COMMAND_REJECTED", "error": str(exc)},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(outcome, status=status.HTTP_202_ACCEPTED)
