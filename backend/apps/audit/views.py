from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import AuditLog
from apps.audit.serializers import AuditLogSerializer
from apps.junctions.models import Junction


class JunctionHistoryView(APIView):
    @extend_schema(
        summary="Retrieve filterable immutable audit history for a junction",
        parameters=[
            OpenApiParameter("event_type", str, required=False),
            OpenApiParameter("direction", str, required=False),
            OpenApiParameter("mode", str, required=False),
            OpenApiParameter("limit", int, required=False),
        ],
    )
    def get(self, request: Request, junction_id: str) -> Response:
        junction = get_object_or_404(Junction, id=junction_id)
        queryset = AuditLog.objects.filter(junction=junction).order_by("-created_at")

        event_type = request.query_params.get("event_type")
        direction = request.query_params.get("direction")
        mode = request.query_params.get("mode")
        limit_raw = request.query_params.get("limit", "100")

        if event_type:
            queryset = queryset.filter(event_type__iexact=event_type.strip())
        if direction:
            queryset = queryset.filter(direction__iexact=direction.strip())
        if mode:
            queryset = queryset.filter(mode__iexact=mode.strip())

        try:
            limit = min(max(int(limit_raw), 1), 500)
        except ValueError:
            limit = 100

        logs = queryset[:limit]
        serializer = AuditLogSerializer(logs, many=True)
        return Response(
            {
                "junction_id": junction.id,
                "count": len(serializer.data),
                "history": serializer.data,
            },
            status=status.HTTP_200_OK,
        )
