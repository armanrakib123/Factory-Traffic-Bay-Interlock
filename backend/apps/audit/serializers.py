from rest_framework import serializers

from apps.audit.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    junction_id = serializers.CharField(source="junction.id", read_only=True)

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "junction_id",
            "event_type",
            "direction",
            "mode",
            "description",
            "previous_state",
            "new_state",
            "created_at",
        ]
        read_only_fields = fields
