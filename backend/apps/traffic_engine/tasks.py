from celery import shared_task


@shared_task
def advance_junction_transition_task(junction_id: str) -> dict:
    from apps.traffic_engine.services.orchestrator import orchestrator

    return orchestrator.advance_transition_timer(junction_id)
