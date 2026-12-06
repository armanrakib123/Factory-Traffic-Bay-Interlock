import os
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-insecure-factory-interlock-secret-key")
DEBUG = os.getenv("DJANGO_DEBUG", "true").lower() == "true"

ALLOWED_HOSTS = [
    h.strip()
    for h in os.getenv(
        "DJANGO_ALLOWED_HOSTS",
        "localhost,127.0.0.1,0.0.0.0,backend,.onrender.com,.up.railway.app,.vercel.app,.fly.dev,*",
    ).split(",")
    if h.strip()
]
for _extra_host in (
    os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip(),
    os.getenv("RAILWAY_PUBLIC_DOMAIN", "").strip(),
    "factory-traffic-bay-interlock.onrender.com",
):
    if _extra_host and _extra_host not in ALLOWED_HOSTS and "*" not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_extra_host)

USE_X_FORWARDED_HOST = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "apps.junctions",
    "apps.telemetry",
    "apps.controllers",
    "apps.audit",
    "apps.traffic_engine",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
APPEND_SLASH = False

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"


def _build_database_config() -> dict:
    running_pytest = "pytest" in sys.modules or any("pytest" in arg for arg in sys.argv)
    if running_pytest and os.getenv("TEST_USE_POSTGRES", "false").lower() != "true":
        return {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": str(BASE_DIR / "db.sqlite3"),
            "OPTIONS": {
                "timeout": 20,
            },
            "TEST": {
                "NAME": str(BASE_DIR / "test_db.sqlite3"),
            },
        }

    database_url = os.getenv("DATABASE_URL")
    if database_url:
        parsed = urlparse(database_url)
        query_params = parse_qs(parsed.query)
        options = {k: v[0] for k, v in query_params.items() if v}
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": parsed.path.lstrip("/"),
            "USER": unquote(parsed.username or "postgres"),
            "PASSWORD": unquote(parsed.password or ""),
            "HOST": parsed.hostname or "localhost",
            "PORT": str(parsed.port or 5432),
            "CONN_MAX_AGE": 60,
            "CONN_HEALTH_CHECKS": True,
            "OPTIONS": options,
        }

    if os.getenv("DB_ENGINE", "").lower() == "postgresql" or os.getenv("POSTGRES_DB"):
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("POSTGRES_DB", os.getenv("DB_NAME", "factory_traffic")),
            "USER": os.getenv("POSTGRES_USER", os.getenv("DB_USER", "postgres")),
            "PASSWORD": os.getenv("POSTGRES_PASSWORD", os.getenv("DB_PASSWORD", "postgres")),
            "HOST": os.getenv("POSTGRES_HOST", os.getenv("DB_HOST", "localhost")),
            "PORT": os.getenv("POSTGRES_PORT", os.getenv("DB_PORT", "5432")),
            "CONN_MAX_AGE": 60,
            "CONN_HEALTH_CHECKS": True,
        }

    return {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(BASE_DIR / "db.sqlite3"),
        "OPTIONS": {
            "timeout": 20,
        },
        "TEST": {
            "NAME": str(BASE_DIR / "test_db.sqlite3"),
        },
    }


DATABASES = {"default": _build_database_config()}

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CORS_ALLOW_ALL_ORIGINS = os.getenv("CORS_ALLOW_ALL_ORIGINS", "true").lower() == "true"
CORS_ALLOWED_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ALLOWED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,https://factoryfloortraffic-gamma.vercel.app",
    ).split(",")
    if o.strip()
]
CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "DJANGO_CSRF_TRUSTED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,https://factoryfloortraffic-gamma.vercel.app,https://factory-traffic-bay-interlock.onrender.com,https://*.onrender.com,https://*.vercel.app",
    ).split(",")
    if o.strip()
]

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
    ],
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Factory Floor Traffic & Bay Interlock API",
    "DESCRIPTION": (
        "Industrial IoT Event-Driven Backend for Factory Floor Traffic Signal Control, "
        "Safety Interlocks, Emergency Preemption, and PLC Controller Simulation."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# Traffic Engine Timing & PLC Configuration
YELLOW_DURATION_SECONDS = int(os.getenv("YELLOW_DURATION_SECONDS", "5"))
ALL_RED_DURATION_SECONDS = int(os.getenv("ALL_RED_DURATION_SECONDS", "2"))
MANUAL_OVERRIDE_TIMEOUT_SECONDS = int(os.getenv("MANUAL_OVERRIDE_TIMEOUT_SECONDS", "300"))
CONTROLLER_ACK_TIMEOUT_SECONDS = int(os.getenv("CONTROLLER_ACK_TIMEOUT_SECONDS", "15"))

# Optional Celery integration (in-process non-blocking scheduler is active by default)
ENABLE_CELERY = os.getenv("ENABLE_CELERY", "false").lower() == "true"
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
