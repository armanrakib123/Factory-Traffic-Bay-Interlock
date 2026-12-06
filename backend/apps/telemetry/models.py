from django.db import models

from apps.junctions.models import Junction


class ProcessedEvent(models.Model):
    event_id = models.CharField(max_length=150, primary_key=True)
    junction = models.ForeignKey(
        Junction,
        on_delete=models.CASCADE,
        related_name="processed_events",
    )
    vehicle_id = models.CharField(max_length=120)
    vehicle_type = models.CharField(max_length=32)
    direction = models.CharField(max_length=16)
    event_type = models.CharField(max_length=32)
    sequence_no = models.BigIntegerField()
    event_timestamp = models.DateTimeField()
    processing_status = models.CharField(max_length=32, default="PROCESSED")
    processed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-processed_at"]
        indexes = [
            models.Index(fields=["junction", "processed_at"]),
        ]
