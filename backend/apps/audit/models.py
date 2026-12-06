import uuid

from django.db import models

from apps.junctions.models import Junction


class AuditLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    junction = models.ForeignKey(
        Junction,
        on_delete=models.CASCADE,
        related_name="audit_logs",
    )
    event_type = models.CharField(max_length=64, db_index=True)
    direction = models.CharField(max_length=16, null=True, blank=True, db_index=True)
    mode = models.CharField(max_length=32, db_index=True)
    description = models.TextField()
    previous_state = models.JSONField(default=dict)
    new_state = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["junction", "created_at"]),
            models.Index(fields=["junction", "event_type"]),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("Audit logs are append-only and immutable.")
