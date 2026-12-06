from rest_framework import serializers

from apps.traffic_engine.domain import ControllerAckStatus


class ControllerAckSerializer(serializers.Serializer):
    command_id = serializers.CharField(
        max_length=100,
        required=False,
        allow_null=True,
        allow_blank=True,
    )
    junction_id = serializers.CharField(max_length=64, allow_blank=False, trim_whitespace=True)
    status = serializers.ChoiceField(choices=[s.value for s in ControllerAckStatus])
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    delay_ms = serializers.IntegerField(min_value=0, max_value=30000, required=False, default=0)


class SimulatorConfigSerializer(serializers.Serializer):
    plc_simulation_mode = serializers.ChoiceField(
        choices=["AUTO_ACK", "MANUAL_HOLD", "DELAYED_ACK", "NACK_NEXT", "OFFLINE"]
    )
    plc_ack_delay_ms = serializers.IntegerField(min_value=20, max_value=30000, required=False)
