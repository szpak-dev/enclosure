from django.apps import AppConfig
from modwire_hex.django import DjangoRequest
from starlette.types import ASGIApp

from ..shared.http.routes import HttpRoutes


class McpConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "enclosure.mcp"

    def ready(self) -> None:
        with DjangoRequest.enter_scope() as scope:
            routes: HttpRoutes = scope.get(HttpRoutes)
            routes.middleware.append(self.mount)

    def mount(self, application: ASGIApp) -> ASGIApp:
        from .application import McpApplication, RoutingApplication

        return RoutingApplication(django=application, mcp=McpApplication().build())
