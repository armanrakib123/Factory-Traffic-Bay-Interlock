from rest_framework import serializers

from apps.traffic_engine.domain import Direction, EventType, VehicleType


class TelemetryEventSerializer(serializers.Serializer):
    event_id = serializers.CharField(max_length=150, allow_blank=False, trim_whitespace=True)
    junction_id = serializers.CharField(max_length=64, required=False, allow_blank=False, trim_whitespace=True)
    vehicle_id = serializers.CharField(max_length=120, allow_blank=False, trim_whitespace=True)
    vehicle_type = serializers.ChoiceField(choices=[e.value for e in VehicleType])
    direction = serializers.ChoiceField(choices=[d.value for d in Direction])
    event_type = serializers.ChoiceField(choices=[t.value for t in EventType])
    sequence_no = serializers.IntegerField(min_value=1)
    timestamp = serializers.DateTimeField()
