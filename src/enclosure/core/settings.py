import os
from pathlib import Path

import dj_database_url
import structlog
from corsheaders.defaults import default_headers, default_methods
from django.conf import global_settings
from dotenv import load_dotenv

from ..shared.contracts.health_storage import HealthArtifactLimit

load_dotenv()


PACKAGE_DIR = Path(__file__).resolve().parent.parent
BASE_DIR = PACKAGE_DIR.parent.parent
APPS_DIR = PACKAGE_DIR / "apps"
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me")
DEBUG = os.getenv("DEBUG", "0") == "1"
ALLOWED_HOSTS = [h for h in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]
LOCAL_HOSTS = {"localhost", "127.0.0.1", "[::1]", "::1", "testserver"}
LOCAL_DEVELOPMENT = DEBUG or bool(ALLOWED_HOSTS) and all(host in LOCAL_HOSTS for host in ALLOWED_HOSTS)
RELEASE_VERSION = os.getenv("ENCLOSURE_RUNTIME_VERSION", "0.0.0+dev")
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True


INSTALLED_APPS = [
    "axes",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "health_check",
    "ninja_extra",
    "pgvector.django",
    "modwire_hex.django.apps.ModwireConfig",
    "enclosure.browser.adapters.http.apps.BrowserHttpConfig",
    "enclosure.diagnostics.apps.DiagnosticsConfig",
    "enclosure.diagrams.apps.DiagramsConfig",
    "enclosure.languages.apps.LanguagesConfig",
    "enclosure.mcp.apps.McpConfig",
    "enclosure.scaffoldings.apps.ScaffoldingsDjangoConfig",
    "enclosure.records.apps.RecordsConfig",
    "enclosure.projects.apps.ProjectsConfig",
    "enclosure.security.apps.SecurityConfig",
    "enclosure.notifications.apps.NotificationsConfig",
]

MIDDLEWARE = [
    "modwire_hex.django.middleware.RequestScopeMiddleware",
    "enclosure.security.middleware.SecurityOutcomeMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.http.ConditionalGetMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "enclosure.shared.siren.middleware.SirenMiddleware",
    "enclosure.security.middleware.BrowserSessionMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "axes.middleware.AxesMiddleware",
]
if LOCAL_DEVELOPMENT:
    CORS_ALLOW_ALL_ORIGINS = True
    CORS_ALLOW_HEADERS = list(default_headers)
    CORS_ALLOW_METHODS = list(default_methods)
AUTHENTICATION_BACKENDS = ["axes.backends.AxesStandaloneBackend", *global_settings.AUTHENTICATION_BACKENDS]
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = 1
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]
MODWIRE = {
    "APPLICATION": "enclosure.autowiring.application",
    "NINJA": {"title": "Enclosure API", "version": RELEASE_VERSION},
}
MODWIRE_CACHE_DIRECTORY = os.getenv("MODWIRE_CACHE_DIRECTORY", str(BASE_DIR / ".dev" / "modwire-cache"))
MODWIRE_CACHE_MAX_BYTES = int(os.getenv("MODWIRE_CACHE_MAX_BYTES", "1073741824"))
PROJECT_HEALTH_MAX_CONCURRENCY = int(os.getenv("PROJECT_HEALTH_MAX_CONCURRENCY", "1"))
PROJECT_HEALTH_TIMEOUT_SECONDS = int(os.getenv("PROJECT_HEALTH_TIMEOUT_SECONDS", "60"))
PROJECT_HEALTH_WORKER_READY_TIMEOUT_SECONDS = int(os.getenv("PROJECT_HEALTH_WORKER_READY_TIMEOUT_SECONDS", "15"))
PROJECT_HEALTH_CACHE_DIRECTORY = os.getenv(
    "PROJECT_HEALTH_CACHE_DIRECTORY",
    str(BASE_DIR / ".dev" / "health-cache"),
)
PROJECT_HEALTH_CACHE_MAX_BYTES = int(os.getenv("PROJECT_HEALTH_CACHE_MAX_BYTES", "1073741824"))
PROJECT_HEALTH_CACHE_TTL_SECONDS = int(
    os.getenv("PROJECT_HEALTH_CACHE_TTL_SECONDS", str(HealthArtifactLimit.RETENTION_SECONDS))
)
SECURITY_APPROVAL_TTL_SECONDS = int(os.getenv("SECURITY_APPROVAL_TTL_SECONDS", "900"))
SECURITY_BEARER_MAX_AGE_SECONDS = int(os.getenv("SECURITY_BEARER_MAX_AGE_SECONDS", "3600"))
SECURITY_LOCAL_ACTOR_ID = os.getenv("SECURITY_LOCAL_ACTOR_ID", "local-development")
SECURITY_MCP_AUTH_REQUIRED = os.getenv("SECURITY_MCP_AUTH_REQUIRED", "0" if LOCAL_DEVELOPMENT else "1") == "1"
SECURITY_MCP_ISSUER_URL = os.getenv("SECURITY_MCP_ISSUER_URL", "https://localhost/")
SECURITY_MCP_RESOURCE_URL = os.getenv("SECURITY_MCP_RESOURCE_URL", "https://localhost/mcp")
SIRENITY = {
    "MCP_OPENAPI": "enclosure.mcp.application.RoutingApplication.factory.schema",
    "OPENAPI": "enclosure.core.siren.http_openapi_schema",
    "POLICY": "sirenity.SirenAllowAllPolicy",
    "SOURCE_PATH": "/api",
    "PUBLIC_PATH": "/siren",
    "PROFILES": ["sirenity.SirenStructuredFormProfile"],
}
SIRENITY_ROOT = "/siren/"
ROOT_URLCONF = "enclosure.core.urls"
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
            ]
        },
    }
]
ASGI_APPLICATION = "enclosure.core.asgi.application"
WSGI_APPLICATION = "enclosure.core.wsgi.application"
database = dj_database_url.config()
DATABASES = {"default": database}
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / ".dev" / "static"
STATICFILES_DIRS = []
STORAGES = {
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
RECORDS_EMBEDDING_DIMENSIONS = 384
RECORDS_EMBEDDINGS_ENABLED = os.getenv("RECORDS_EMBEDDINGS_ENABLED", "1") == "1"
RECORDS_EMBEDDING_PROVIDER = os.getenv("RECORDS_EMBEDDING_PROVIDER", "deterministic")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": "structlog.stdlib.ProcessorFormatter",
            "processor": structlog.processors.JSONRenderer(),
        }
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json"}},
    "root": {"handlers": ["console"], "level": os.getenv("LOG_LEVEL", "INFO")},
}
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
    ],
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)
