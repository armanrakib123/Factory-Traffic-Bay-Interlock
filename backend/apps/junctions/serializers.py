from rest_framework import serializers

from apps.traffic_engine.domain import CommandIntent, Direction


class CreateJunctionSerializer(serializers.Serializer):
    id = serializers.CharField(max_length=64, required=False, allow_blank=False, trim_whitespace=True)
    name = serializers.CharField(max_length=120, allow_blank=False, trim_whitespace=True)
    location = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    enabled = serializers.BooleanField(required=False, default=True)
    active = serializers.BooleanField(required=False)

    def validate(self, attrs):
        if "active" in attrs and "enabled" not in self.initial_data:
            attrs["enabled"] = attrs["active"]
        return attrs


class JunctionCommandSerializer(serializers.Serializer):
    command = serializers.ChoiceField(choices=[c.value for c in CommandIntent])
    direction = serializers.ChoiceField(
        choices=[d.value for d in Direction],
        required=False,
        allow_null=True,
    )
