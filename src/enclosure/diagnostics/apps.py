from django.apps import AppConfig


class DiagnosticsConfig(AppConfig):
    default_auto_field: str = "django.db.models.BigAutoField"
    name: str = "enclosure.diagnostics"
