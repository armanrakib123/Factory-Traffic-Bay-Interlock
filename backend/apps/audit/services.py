from __future__ import annotations

from apps.audit.models import AuditLog
from apps.junctions.models import Junction
from apps.traffic_engine.domain import AuditEventRecord, TrafficMode


class AuditService:
    """Append-only audit logging service."""

    @staticmethod
    def record_all(
        junction: Junction,
        mode: TrafficMode,
        records: list[AuditEventRecord],
    ) -> list[AuditLog]:
        created: list[AuditLog] = []
        for rec in records:
            created.append(
                AuditLog.objects.create(
                    junction=junction,
                    event_type=rec.event_type,
                    direction=rec.direction.value if rec.direction else None,
                    mode=mode.value,
                    description=rec.description,
                    previous_state=rec.previous_state,
                    new_state=rec.new_state,
                )
            )
        return created
