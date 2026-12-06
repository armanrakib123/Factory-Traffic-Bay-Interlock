from django.contrib import admin
from django.db import connection
from django.urls import path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.audit.views import JunctionHistoryView
from apps.controllers.views import ControllerAckView, SimulatorConfigView
from apps.junctions.views import (
    JunctionCommandView,
    JunctionDetailView,
    JunctionListCreateView,
    JunctionQueuesView,
    JunctionStateView,
)
from apps.telemetry.views import TelemetryEventView


@api_view(["GET"])
def health_check(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return Response(
        {
            "status": "ok",
            "service": "factory-traffic-interlock",
            "database": connection.vendor,
        }
    )


urlpatterns = [
    path("admin/", admin.site.urls),
    re_path(r"^api/health/?$", health_check, name="health-check"),
    re_path(r"^api/telemetry/events/?$", TelemetryEventView.as_view(), name="telemetry-events"),
    re_path(r"^api/junctions/?$", JunctionListCreateView.as_view(), name="junction-list-create"),
    re_path(
        r"^api/junctions/(?P<junction_id>[a-zA-Z0-9_-]+)/?$",
        JunctionDetailView.as_view(),
        name="junction-detail",
    ),
    re_path(
        r"^api/junctions/(?P<junction_id>[a-zA-Z0-9_-]+)/state/?$",
        JunctionStateView.as_view(),
        name="junction-state",
    ),
    re_path(
        r"^api/junctions/(?P<junction_id>[a-zA-Z0-9_-]+)/queues/?$",
        JunctionQueuesView.as_view(),
        name="junction-queues",
    ),
    re_path(
        r"^api/junctions/(?P<junction_id>[a-zA-Z0-9_-]+)/commands/?$",
        JunctionCommandView.as_view(),
        name="junction-commands",
    ),
    re_path(
        r"^api/junctions/(?P<junction_id>[a-zA-Z0-9_-]+)/history/?$",
        JunctionHistoryView.as_view(),
        name="junction-history",
    ),
    re_path(
        r"^api/junctions/(?P<junction_id>[a-zA-Z0-9_-]+)/simulator/?$",
        SimulatorConfigView.as_view(),
        name="junction-simulator",
    ),
    re_path(r"^api/controller/ack/?$", ControllerAckView.as_view(), name="controller-ack"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]
