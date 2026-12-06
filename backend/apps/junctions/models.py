from django.db import models


def default_all_red() -> dict[str, str]:
    return {
        "NORTH": "RED",
        "SOUTH": "RED",
        "EAST": "RED",
        "WEST": "RED",
    }


class Junction(models.Model):
    id = models.CharField(max_length=64, primary_key=True)
    name = models.CharField(max_length=120)
    location = models.CharField(max_length=255, blank=True, default="")
    enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return f"{self.name} ({self.id})"


class JunctionState(models.Model):
    junction = models.OneToOneField(
        Junction,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="state",
    )
    mode = models.CharField(max_length=32, default="AUTOMATIC")
    desired_signals = models.JSONField(default=default_all_red)
    actual_signals = models.JSONField(default=default_all_red)
    transition_phase = models.CharField(max_length=32, default="IDLE_ALL_RED")
    active_phase = models.CharField(max_length=32, null=True, blank=True)
    target_phase = models.CharField(max_length=32, null=True, blank=True)
    transition_started_at = models.DateTimeField(null=True, blank=True)
    transition_deadline = models.DateTimeField(null=True, blank=True)
    controller_status = models.CharField(max_length=32, default="ONLINE")
    pending_command_id = models.CharField(max_length=100, null=True, blank=True)
    plc_simulation_mode = models.CharField(max_length=32, default="AUTO_ACK")
    plc_ack_delay_ms = models.PositiveIntegerField(default=150)
    manual_override_phase = models.CharField(max_length=32, null=True, blank=True)
    manual_override_expires_at = models.DateTimeField(null=True, blank=True)
    version = models.BigIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"State({self.junction_id}: {self.mode}/{self.transition_phase})"


class VehicleQueueItem(models.Model):
    junction = models.ForeignKey(
        Junction,
        on_delete=models.CASCADE,
        related_name="queue_items",
    )
    vehicle_id = models.CharField(max_length=120)
    vehicle_type = models.CharField(max_length=32)
    direction = models.CharField(max_length=16, db_index=True)
    sequence_no = models.BigIntegerField()
    arrived_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("junction", "vehicle_id")
        ordering = ["arrived_at", "id"]
        indexes = [
            models.Index(fields=["junction", "direction", "arrived_at"]),
        ]


class VehicleSequenceTracker(models.Model):
    junction = models.ForeignKey(
        Junction,
        on_delete=models.CASCADE,
        related_name="sequence_trackers",
    )
    vehicle_id = models.CharField(max_length=120)
    last_sequence_no = models.BigIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("junction", "vehicle_id")
