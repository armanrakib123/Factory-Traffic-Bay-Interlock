import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
application = get_wsgi_application()

try:
    from apps.traffic_engine.services.orchestrator import orchestrator

    orchestrator.ensure_default_junction()
    orchestrator.recover_incomplete_transitions()
except Exception:
    pass
