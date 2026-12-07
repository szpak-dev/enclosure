from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property

from django.http import HttpRequest, HttpResponse
from modwire_hex.django import DjangoRequest
from sirenity import SirenDjangoMiddleware

from .service import SirenConfigurationService


@dataclass(frozen=True)
class SirenMiddleware:
    get_response: Callable[[HttpRequest], HttpResponse]

    def __call__(self, request: HttpRequest) -> HttpResponse:
        return self._middleware(request)

    @cached_property
    def _middleware(self) -> SirenDjangoMiddleware:
        with DjangoRequest.enter_scope() as scope:
            configuration = scope.get(SirenConfigurationService).http
        return configuration.django(self.get_response)
