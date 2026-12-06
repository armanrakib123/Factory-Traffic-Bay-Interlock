from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.controllers.serializers import ControllerAckSerializer, SimulatorConfigSerializer
from apps.junctions.models import Junction
from apps.traffic_engine.services.orchestrator import orchestrator


class ControllerAckView(APIView):
    @extend_schema(
        request=ControllerAckSerializer,
        summary="Simulate PLC controller ACK, NACK, OFFLINE, or delayed ACK",
    )
    def post(self, request: Request) -> Response:
        serializer = ControllerAckSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"status": "INVALID_PAYLOAD", "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        junction_id = data["junction_id"]
        get_object_or_404(Junction, id=junction_id)

        cmd_id = data.get("command_id") or None
        outcome = orchestrator.process_controller_ack(
            junction_id=junction_id,
            command_id=cmd_id,
            status=data["status"],
            reason=data.get("reason", ""),
            delay_ms=data.get("delay_ms", 0),
        )
        http_status = (
            status.HTTP_202_ACCEPTED
            if outcome.get("status") == "SCHEDULED_DELAYED_ACK"
            else status.HTTP_200_OK
        )
        return Response(outcome, status=http_status)


class SimulatorConfigView(APIView):
    @extend_schema(
        request=SimulatorConfigSerializer,
        summary="Configure PLC simulator behavior for a junction",
    )
    def post(self, request: Request, junction_id: str) -> Response:
        get_object_or_404(Junction, id=junction_id)
        serializer = SimulatorConfigSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"status": "INVALID_PAYLOAD", "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )
        data = serializer.validated_data
        result = orchestrator.update_simulator_config(
            junction_id=junction_id,
            plc_simulation_mode=data["plc_simulation_mode"],
            plc_ack_delay_ms=data.get("plc_ack_delay_ms"),
        )
        return Response(result, status=status.HTTP_200_OK)
