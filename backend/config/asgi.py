import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
application = get_asgi_application()

try:
    from apps.traffic_engine.services.orchestrator import orchestrator

    orchestrator.ensure_default_junction()
    orchestrator.recover_incomplete_transitions()
except Exception:
    pass
