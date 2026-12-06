from django.db import models

from apps.junctions.models import Junction


class ControllerCommand(models.Model):
    command_id = models.CharField(max_length=100, primary_key=True)
    junction = models.ForeignKey(
        Junction,
        on_delete=models.CASCADE,
        related_name="controller_commands",
    )
    desired_signals = models.JSONField()
    reason = models.CharField(max_length=150, blank=True, default="")
    status = models.CharField(max_length=32, default="PENDING", db_index=True)
    response_reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["junction", "status", "created_at"]),
        ]
