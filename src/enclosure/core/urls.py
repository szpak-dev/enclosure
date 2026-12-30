from django.contrib import admin
from django.urls import URLPattern, path
from health_check.views import HealthCheckView
from modwire_hex.django import DjangoRequest

from ..shared.http.routes import HttpRoutes
from .api import api


class ApplicationRoutes:
    def patterns(self) -> tuple[URLPattern, ...]:
        with DjangoRequest.enter_scope() as scope:
            routes: HttpRoutes = scope.get(HttpRoutes)
            return tuple(routes.urls)


urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "health/",
        HealthCheckView.as_view(checks=("health_check.checks.Database",)),
    ),
    path("api/", api.urls),
    *ApplicationRoutes().patterns(),
]
