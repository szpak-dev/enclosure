from django.apps import AppConfig


class SecurityConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "enclosure.security"
    verbose_name = "Security"

    def ready(self) -> None:
        from .http_errors import SecurityExceptionHandlers

        SecurityExceptionHandlers().configure()
