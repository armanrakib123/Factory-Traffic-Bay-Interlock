from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _configure_sqlite_wal(sender, connection, **kwargs) -> None:
    if connection.vendor == "sqlite":
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.execute("PRAGMA busy_timeout=20000;")


class JunctionsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.junctions"

    def ready(self) -> None:
        connection_created.connect(_configure_sqlite_wal, dispatch_uid="configure_sqlite_wal")
