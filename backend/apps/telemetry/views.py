from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.junctions.models import Junction
from apps.telemetry.serializers import TelemetryEventSerializer
from apps.traffic_engine.domain import QueueUnderflowError, SafetyViolationError
from apps.traffic_engine.services.orchestrator import orchestrator


class TelemetryEventView(APIView):
    @extend_schema(
        request=TelemetryEventSerializer,
        summary="Ingest idempotent vehicle arrival/clearance telemetry event",
    )
    def post(self, request: Request) -> Response:
        serializer = TelemetryEventSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "status": "INVALID_PAYLOAD",
                    "errors": serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        junction_id = data.get("junction_id")
        if junction_id and not Junction.objects.filter(id=junction_id).exists():
            return Response(
                {
                    "status": "JUNCTION_NOT_FOUND",
                    "error": f"Junction '{junction_id}' does not exist.",
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            outcome = orchestrator.ingest_telemetry(
                event_id=data["event_id"],
                vehicle_id=data["vehicle_id"],
                vehicle_type=data["vehicle_type"],
                direction=data["direction"],
                event_type=data["event_type"],
                sequence_no=data["sequence_no"],
                event_timestamp=data["timestamp"],
                junction_id=junction_id,
            )
        except QueueUnderflowError as exc:
            return Response(
                {
                    "status": "REJECTED_QUEUE_UNDERFLOW",
                    "event_id": data["event_id"],
                    "error": str(exc),
                },
                status=status.HTTP_409_CONFLICT,
            )
        except SafetyViolationError as exc:
            return Response(
                {
                    "status": "SAFETY_VIOLATION",
                    "event_id": data["event_id"],
                    "error": str(exc),
                },
                status=status.HTTP_409_CONFLICT,
            )

        http_status = (
            status.HTTP_201_CREATED
            if outcome.status == "PROCESSED"
            else status.HTTP_200_OK
        )
        return Response(
            {
                "status": outcome.status,
                "message": outcome.message,
                "event_id": outcome.event_id,
                "junction_id": outcome.junction_id,
                "command_id": outcome.command_id,
            },
            status=http_status,
        )
