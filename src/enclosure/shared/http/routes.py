from collections.abc import Callable
from dataclasses import dataclass, field

from django.urls import URLPattern
from starlette.types import ASGIApp
from wireup import injectable


@injectable
@dataclass(frozen=True)
class HttpRoutes:
    urls: list[URLPattern] = field(default_factory=list, init=False)
    middleware: list[Callable[[ASGIApp], ASGIApp]] = field(default_factory=list, init=False)

    def wrap(self, application: ASGIApp) -> ASGIApp:
        for mount in self.middleware:
            application = mount(application)
        return application
