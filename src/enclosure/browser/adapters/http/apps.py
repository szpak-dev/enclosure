from django.apps import AppConfig
from django.urls import path
from modwire_hex.django import DjangoRequest

from ....shared.http.routes import HttpRoutes
from .views import BrowserIndexView


class BrowserHttpConfig(AppConfig):
    name = "enclosure.browser.adapters.http"
    label = "browser_http"

    def ready(self) -> None:
        with DjangoRequest.enter_scope() as scope:
            routes: HttpRoutes = scope.get(HttpRoutes)
            routes.urls.append(path("", BrowserIndexView.as_view()))
